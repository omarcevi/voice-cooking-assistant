# Dry run

| Step | Where | Time | Result |
|---|---|---|---|
| Cloud Shell start after a long break | Chrome, instructor account | ~70 s | Disk unarchive message, then prompt |
| Mic in Cloud Shell Web Preview + `adk web` | Instructor, Chrome | — | Works: Turkish answer, interrupt works |
| `./lab/setup.sh`, already set-up project | macOS | 13 s | All ✅ |
| `./lab/setup.sh`, brand-new project | macOS | 40 s | All ✅ |
| `gcloud run deploy --source` (slide command) | macOS, existing repo | 73 s | Works over `wss://` |
| Same, brand-new project | macOS | 74 s (2nd try) | 1st try failed on IAM propagation, see VERIFIED.md |
| `./lab/cleanup.sh -y` | both projects | ~20 s | Nothing billable left |
| Web page: mic, interrupt, timer, photo, camera | Instructor, Chrome on Mac | — | Works |

Not yet run: the whole guide from a fresh Cloud Shell, iPhone Safari, Android Chrome.
