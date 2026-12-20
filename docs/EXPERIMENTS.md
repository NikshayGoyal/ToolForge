# Experiment ledger

Keep this file with the original split. A changed model, tokenizer, schema parser or prompt is a new experiment. Archive names below refer to the private evidence bundle. SHA-256 values are in results/development.json. The notebook numbers identify research steps, not package versions.

| Step | What changed | Archive or evidence | Decision |
|---|---|---|---|
| 01 | Audit first-turn ToolACE data | ToolForge-01-ToolACE-Audit.zip | Split by connected queries and tool families |
| 02 | Initial greedy prompt | ToolForge-02-Dev.zip | 41/96. Diagnose trailing content |
| 03 | Add concise output contract | ToolForge-03-Prompt.zip | 63/96. Keep |
| 04 | Stop on complete JSON object | ToolForge-04-Stop.zip | 67/96. Freeze comparator |
| 05, 05b | Probe training and resolve incompatible optional dependency | ToolForge-05-Probe.zip and ToolForge-05b-Probe.zip | Zero steps in failed trial. Eight successful in retry |
| 06 | Tokenization and label review | ToolForge-06-Audit.zip | 62 long rows and one ambiguous date example excluded |
| 07 | One epoch, rank 16 | ToolForge-07-LoRA.zip | Save four adapters. Keep step number distinct from sample count |
| 08 | Evaluate final adapter | ToolForge-08-Paired.zip | 66/96. No gain |
| 09 | Compare intermediate adapters | ToolForge-09-Checkpoints.zip | 55, 61, 67 hits. Choose step 375 as efficiency candidate |
| 10 | Other 402 development examples | ToolForge-10-Confirmation.zip | 239 vs 248. No confirmed superiority |
| 11 | Review 187 cases missed by either model | ToolForge-11-Errors.zip | 107 argument misses shared |
| 12 | More detailed instructions | ToolForge-12-Grounding.zip | 243 vs 248. Revert |
| 13 | Original locked test and 64 order reversals per model | ToolForge-13-Heldout.zip verified | Never use for model selection |

## Secondary work after freezing

- The scorecard reports paired counts, grouped bootstrap, numeric sensitivity, the original validator, deeper warnings and an offline retry simulation. Main test and order metrics stay separate.
- The simple policy calls step 375 once, retries the unadapted base only on V1 rejection, and rejects if that also fails. No label is consulted for routing. The extra calls and token costs are charged even on failed retries. No tuning threshold. A fallback is optional, distinct from a change in the adapter.
- A replay assumes running the base standalone matches disabling the adapter in an attached model. It does not measure switching, queuing or live retry latency. GPU arithmetic may change boundary cases. The synthetic API adds domain checks after this routing step.
- Numeric sensitivity uses recursive equality of integer/float values and preserves boolean types. It is not an API-aware validator. The stricter diagnostic supports common scalar types, arrays, objects, required, enum, min/max and explicit closed nested properties. It does not implement full JSON Schema.
- Prefix-only scores were calculated retrospectively. A second call after a valid first object is a contract violation. Never silently trim it in a dispatcher.
- The public measurements file retains row order, group index, flags, token counts, times and grade categories. Its local ref is a row index, not a ToolACE record identifier.
- The screenshots and live examples in this project use invented orders. No request is made to a real ordering service. The synthetic outcomes are in results/sandbox.json.
