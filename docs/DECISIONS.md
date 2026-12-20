# Decisions

| Decision | Reason |
| --- | --- |
| Initialize the repository in `outputs/TracePilot`. | The chat workspace started without a repository. A self-contained output keeps the deliverable accessible from the chat. |
| Stop in P0 after recording the absent LLM credential. | The operating rules explicitly classify a missing `LLM_API_KEY` as a hard blocker and require a status entry before stopping. |
