# better-embeds
An embed site for images, videos and more, supporting major platforms like YT, IG, TikTok etc.

This project is strictly for educational purposes. It intends to solve the problem of providing an all-in-one embed site for convenience, NOT to provide/distribute/promote copyrighted content. I do not approve of any methods of the project being used for such illicit purposes.

## Supported Sites
- YouTube
- TikTok
- Instagram
- X/Twitter
- Reddit

Keep in mind that the embeds would only be available in places where they are supported. This includes chat apps like Discord and Telegram. 

For clients like Slack, WhatsApp etc., it provides a click-to-play embed to view the embed inside a browser, since they do not support the embed directly.


## How To Use
Simply append any supported URL in front of the hosted instance, such as this: 

```text
https://be.redac.me/https://youtu.be/dQw4w9WgXcQ
https://be.redac.me/www.instagram.com/reel/DfhtaCesEBZ/
https://be.redac.me/?url=https://x.com/user/status/910031516746514432
```

(Note: The instance running in this example isn't guaranteed to be running in the future.)


## Self-Host

Install Python >3.12 and run the following command:

```bash
git clone https://github.com/redac1ed/better-embeds.git
cd better-embeds

python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

uvicorn app.main:app --reload
```

After running the command, open `http://127.0.0.1:8000` and check out `/docs` for more information about the API schema.

To run it behind a reverse proxy like nginx/cloudflared, pass `--proxy-headers` / `--forwarded-allow-ips=*` before running the server, to ensure that URLs and oEmbeds use `https://`.


## API schema

| Endpoint | Description |
| --- | --- |
| `GET /api/embed?url=<link>` | Resolve a URL to a JSON `Embed` payload |
| `GET \| HEAD /api/stream/{provider}/{media_id}` | Media relay (mainly for YT) |
| `GET /oembed.json` | oEmbed JSON metadata used by chat clients |
| `GET /api/health` | Health check |


## License

MIT License.