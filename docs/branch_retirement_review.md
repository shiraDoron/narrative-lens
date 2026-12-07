# Branch and worktree retirement review

Snapshot: remote `main` at `2f26588`, integration at merge `906bd87`.
Ancestry and a reachable tag preserve commits, not uncommitted or ignored
files and not proof that a different user is inactive. No deletion was made.

| Ref | Tip | On remote main? | Recoverability and disposition |
| --- | --- | --- | --- |
| `origin/thesis-hardening` | `5ed9ef5` | yes | No associated local worktree; tip is reachable from `main` and tag `thesis/feature-noise-v1`. Conditional retirement candidate only after confirming nobody is working on it. |
| local `clean-main` | `5c9562a` | yes | No associated local worktree; exact tip is tagged `thesis/dataset-baseline-v1`. Conditional retirement candidate only after confirming no external use. |
| `research/feature-noise-v2` | `e582453` | no | Integrated, but its `final_project` worktree has 307 changed/untracked paths and ignored stores. Retain. |
| `research/evaluation-and-reproducibility` | `46f2b97` | no | Integrated and tagged; its worktree has private local exports. Retain. |
| `research/integrated-narrative-neutralization` | `d03914b` | no | Integrated and tagged; its worktree has private local inputs. Retain. |
| `research/oracle-and-semantic-noise` | `0d5c12e` | no | Integrated and tagged; its worktree contains local workbooks, keys and review decisions. Retain. |
| `research/semantic-narrative` | `1c307c6` | no | Integrated and tagged; ignored and external work not exhaustively audited. Retain. |
| `research/semantic-evidence-followup` | `f007d98` | no | Integrated and tagged; further work may be active. Retain. |
| `research/full-thesis-integration` | `906bd87` | no | Open PR source and current worktree. Retain. |
| local `backup-original-history` | `255cac6` | no | Not an ancestor of integration; old data-bearing history. Retain. |
| local `rewrite-tmp` | `6f8debf` | no | Not an ancestor of integration. Retain. |

After a rights-cleared integration reaches `main`, repeat remote-tip, working
tree, ignored-file and tag checks. Confirm external activity with the owner
before retiring any branch. This snapshot cannot authorize removal now.
