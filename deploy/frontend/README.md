# Frontend deployment

Run `deploy/frontend/deploy.sh` as a normal user. The script requests sudo
authorization, installs the npm dependencies, builds the Tauri application and
installs it as `/opt/avalon/frontend/avalon`. A failed build leaves the
existing installation unchanged.

Each user starts that executable from their own desktop entry and provides
`~/.avalon/config.yaml` with their backend host and port. The backend must be
running before the application starts.

