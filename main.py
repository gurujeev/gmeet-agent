import asyncio
from browser_agent import run_browser_agent

if __name__ == "__main__":
    try:
        asyncio.run(run_browser_agent())
    except KeyboardInterrupt:
        print("\\nPameet stopped by user.")
