"""Verify FP16 checkpoint loading, LoRA composition and offload on a tiny CPU model."""

from pathlib import Path
from tempfile import TemporaryDirectory

import torch
from accelerate import dispatch_model, init_empty_weights, load_checkpoint_in_model
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForCausalLM, LlamaConfig


def main():
    config = LlamaConfig(
        vocab_size=32, hidden_size=32, intermediate_size=64, num_hidden_layers=2,
        num_attention_heads=4, num_key_value_heads=4, bos_token_id=1, eos_token_id=2,
    )
    with TemporaryDirectory() as directory:
        path = Path(directory)
        AutoModelForCausalLM.from_config(config).save_pretrained(path / 'base', safe_serialization=True)
        with init_empty_weights():
            base = AutoModelForCausalLM.from_config(config)
        load_checkpoint_in_model(base, path / 'base', device_map={'': 'cpu'}, dtype=torch.float16)
        base.resize_token_embeddings(33)
        lora = LoraConfig(r=2, lora_alpha=4, target_modules=['q_proj', 'v_proj'])
        axes = ['function_more', 'grade_less']
        combo = 'function_more70-grade_less70'
        model = get_peft_model(base, lora, adapter_name=axes[0])
        model.add_adapter(axes[1], lora)
        model.add_weighted_adapter(axes, [.7, .7], adapter_name=combo, combination_type='cat')
        model.set_adapter(combo)
        model.eval()
        prompt = torch.tensor([[1, 4, 7]])
        with torch.no_grad():
            expected = model(prompt).logits

        device_map = {
            'model.embed_tokens': 'cpu', 'model.layers.0': 'cpu', 'model.layers.1': 'disk',
            'model.norm': 'cpu', 'lm_head': 'cpu',
        }
        dispatch_model(base, device_map=device_map, main_device='cpu',
                       offload_dir=str(path / 'offload'), force_hooks=True)
        with torch.no_grad():
            actual = model(prompt).logits
            generated = model.generate(prompt, max_new_tokens=1, pad_token_id=2)
        torch.testing.assert_close(actual, expected, rtol=0, atol=0)
        assert generated.shape[-1] == prompt.shape[-1] + 1
    print('Tiny CPU model produced identical logits after offload and generated one token.')


if __name__ == '__main__':
    main()
