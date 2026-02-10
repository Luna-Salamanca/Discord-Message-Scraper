# Discord Scraper

An interactive TUI tool to scrape Discord message history using a user token.

## Setup
1. **Get Token**: Open Discord in a browser, press `F12`, and find the `Authorization` header in the Network tab.
2. **Configure**: Copy `.env.example` to `.env` and provide your token.
3. **Install Dependencies**: 
   ```bash
   pip install requests python-dotenv questionary PyYAML
   ```

## Usage
```bash
python scraper.py
```

## Features
- **Interactive**: Select guilds and channels using the terminal interface.
- **Configurable**: Use `config.yml` to save frequently used server IDs.
- **Filtering**: Options for bot exclusion and keyword search.
- **Session Managed**: Uses requests.Session for efficient rate-limit handling.

## Troubleshooting
If a channel returns an "Access Denied" error, the provided token lacks permission to read that specific channel's history. These channels are skipped automatically.

---
> [!WARNING]
> Self-bots can lead to account suspension. Use this tool at your own risk.
