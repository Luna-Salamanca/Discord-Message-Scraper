import requests
import json
import os
import time
from datetime import datetime
from dotenv import load_dotenv
import questionary
import yaml

load_dotenv()

class Colors:
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    END = '\033[0m'
    BOLD = '\033[1m'

def log(message, color=Colors.BLUE):
    print(f"{color}{message}{Colors.END}")

class DiscordScraper:
    def __init__(self, token):
        self.base_url = "https://canary.discordapp.com/api/v9"
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": token.strip().replace('"', '').replace("'", ""),
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
        })
        auth = self.session.headers["Authorization"]
        if auth.startswith('yM'):
            self.session.headers["Authorization"] = auth[1:]

    def _request(self, method, endpoint, params=None):
        """Centralized request handler with rate-limit logic."""
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        while True:
            resp = self.session.request(method, url, params=params)
            if resp.status_code == 429:
                retry_after = resp.json().get('retry_after', 1)
                log(f"Rate limited! Waiting {retry_after}s...", Colors.YELLOW)
                time.sleep(retry_after)
                continue
            return resp

    def validate_token(self):
        resp = self._request("GET", "users/@me")
        if resp.status_code == 200:
            user = resp.json()
            log(f"Logged in as: {user['username']}#{user['discriminator']}", Colors.GREEN)
            return True
        return False

    def get_guild_channels(self, guild_id):
        resp = self._request("GET", f"guilds/{guild_id}/channels")
        if resp.status_code != 200:
            log(f"Error fetching channels: {resp.status_code}", Colors.RED)
            return []
        channels = [c for c in resp.json() if c.get('type') in (0, 5)]
        return sorted(channels, key=lambda x: x.get('position', 0))

    def get_channel_metadata(self, channel_id):
        resp = self._request("GET", f"channels/{channel_id}")
        if resp.status_code in (403, 404):
            return None, None
        if resp.status_code != 200:
            return "Unknown Channel", "Unknown Guild"
        
        ch_data = resp.json()
        ch_name = ch_data.get('name', 'Direct Message')
        g_name = "Direct Message"
        
        if g_id := ch_data.get('guild_id'):
            g_resp = self._request("GET", f"guilds/{g_id}")
            if g_resp.status_code == 200:
                g_name = g_resp.json().get('name', 'Unknown Guild')
        return ch_name, g_name

    def scrape(self, channel_id, max_messages=100, filters=None):
        filters = filters or {}
        all_messages = []
        last_id = None
        log("Starting scrape...", Colors.BOLD)
        
        while len(all_messages) < max_messages:
            limit = min(max_messages - len(all_messages), 100)
            params = {"limit": limit}
            if last_id:
                params["before"] = last_id
            
            resp = self._request("GET", f"channels/{channel_id}/messages", params=params)
            
            if resp.status_code == 403:
                log(f"[!] Access Denied: You don't have permission to read messages in channel {channel_id}", Colors.RED)
                return None
            
            messages = resp.json() if resp.status_code == 200 else []
            if not messages:
                break
            
            for msg in messages:
                msg_date = datetime.fromisoformat(msg['timestamp'].replace('Z', '+00:00'))
                if (until := filters.get('until_date')) and msg_date < until:
                    log(f"Reached date limit: {until}", Colors.YELLOW)
                    return all_messages

                content = msg.get('content', '')
                if filters.get('exclude_bots') and msg['author'].get('bot'):
                    continue
                if (kw := filters.get('keywords')) and not any(k.lower() in content.lower() for k in kw):
                    continue
                
                all_messages.append({
                    "id": msg['id'], "author": msg['author']['username'],
                    "author_id": msg['author'].get('id'), "content": content, "timestamp": msg['timestamp']
                })
                if len(all_messages) >= max_messages:
                    break
                
            last_id = messages[-1]['id']
            log(f"   Processed {len(all_messages)} messages...")
            time.sleep(0.5)
        return all_messages

def print_header():
    header = rf"""
{Colors.CYAN}{Colors.BOLD}
$$\                                        $$\  $$$$$$\  
$$ |                                      $$  |$$ ___$$\ 
$$ |$$\   $$\ $$$$$$$\   $$$$$$\         $$  / \_/   $$ |
$$ |$$ |  $$ |$$  __$$\  \____$$\       $$  /    $$$$$ / 
$$ |$$ |  $$ |$$ |  $$ | $$$$$$$ |      \$$<     \___$$\ 
$$ |$$ |  $$ |$$ |  $$ |$$  __$$ |       \$$\  $$\   $$ |
$$ |\$$$$$$  |$$ |  $$ |\$$$$$$$ |        \$$\ \$$$$$$  |
\__| \______/ \__|  \__| \_______|         \__| \______/ 
{Colors.END}
    {Colors.YELLOW}Premium Scraper Tool{Colors.END}
    """
    print(header)

def run():
    print_header()
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        log("No token found in .env!", Colors.RED)
        return

    scraper = DiscordScraper(token)
    if not scraper.validate_token():
        log("Invalid token!", Colors.RED)
        return

    config = {}
    if os.path.exists("config.yml"):
        with open("config.yml", 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f) or {}
    
    saved_guilds = config.get('guilds', [])
    if saved_guilds:
        choices = [questionary.Choice(f"{g['name']} ({g['id']})", g['id']) for g in saved_guilds]
        choices.extend([questionary.Separator(), questionary.Choice("Manual Entry", "MANUAL")])
        g_id = questionary.select("Select a server:", choices=choices).ask()
        if g_id == "MANUAL":
            g_id = questionary.text("Enter Guild ID:").ask()
    else:
        g_id = os.getenv("GUILD_ID") or questionary.text("Enter Guild ID:").ask()
    if not g_id: 
        return

    log("Fetching channels...", Colors.CYAN)
    channels = scraper.get_guild_channels(g_id)
    if not channels:
        log("\n[!] No accessible text channels found.", Colors.RED + Colors.BOLD)
        log("Possible reasons:\n- You are not in the server\n- Token doesn't have permissions to see channels\n- The server ID is incorrect", Colors.YELLOW)
        return

    choices = [questionary.Choice(f"#{c['name']}", c['id']) for c in channels]
    selected = questionary.checkbox(
        "Select channels (Space to select, Enter to confirm):",
        choices=choices,
        validate=lambda x: True if len(x) > 0 else "You must select at least one channel!"
    ).ask()
    
    if not selected:
        return

    count = questionary.text("Messages per channel?", default="100").ask()
    count = int(count) if count and count.isdigit() else 100
    exclude_bots = questionary.confirm("Exclude bots?", default=True).ask()
    for c_id in selected:
        ch_name, g_name = scraper.get_channel_metadata(c_id)
        if not ch_name:
            log(f"\n[!] Skipping ID {c_id}: Access Denied (Forbidden/Not Found)", Colors.RED)
            continue
            
        log(f"\n>> {g_name} > #{ch_name}", Colors.CYAN + Colors.BOLD)
        
        results = scraper.scrape(c_id, max_messages=count, filters={'exclude_bots': exclude_bots})
        if results is None:
            continue
            
        clean_name = "".join(c for c in ch_name if c.isalnum() or c in (' ', '_')).strip().replace(' ', '_')
        filename = f"messages_{clean_name}_{c_id}.json"
        
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=4, ensure_ascii=False)
        log(f"DONE! Saved {len(results)} messages to {filename}", Colors.GREEN)

if __name__ == "__main__":
    try:
        run()
    except KeyboardInterrupt:
        log("\nExiting...", Colors.YELLOW)
