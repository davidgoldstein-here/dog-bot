# Dog finder bot 🐶

A free Telegram bot. Every 15 minutes it scans Yad2 (sale and giveaway), Yad4 and Agora for:

- Cocker spaniel, up to ₪2,500
- Golden retriever, corgi or Australian shepherd, up to ₪1,500 (Aussie alerts come with a high-energy warning)
- Mixes of these breeds count too
- Up to 4 years old, puppies included

Every new match goes straight to your friend on Telegram. When he sees a dog on Facebook, he forwards the post text or a screenshot to the bot, and it answers "match" or "skip" with the reason. If the same dog gets posted again (same phone number, same photo or near-identical text), it's only sent once.

Everything runs free: GitHub Actions does the scheduling, Telegram sends the messages, and Gemini's free tier reads the Hebrew posts.

---

## Setup (about 15 minutes)

### 1. Create the Telegram bot (2 min)
1. In Telegram, open **@BotFather** and send `/newbot`.
2. Give it a name (for example "מוצא כלבים") and a username ending in `bot` (for example `david_dog_finder_bot`).
3. BotFather sends back a **token** that looks like `123456:ABC-xyz...`. Save it.

### 2. Get a free Gemini key (2 min)
1. Go to https://aistudio.google.com/apikey and sign in with any Google account.
2. Click **Create API key** and copy it.

### 3. Put the code on GitHub (5 min)
1. Go to https://github.com/new, name the repo `dog-bot`, and set it to **Public** (public repos get unlimited free run minutes; private repos would run out at this schedule). Click **Create repository**.
2. On the new repo page, click **uploading an existing file** and drag in *all* the files and folders from this zip, **including the `.github` folder**. If your computer hides it, show hidden files first (Mac: Cmd+Shift+. in Finder). Click **Commit changes**.

### 4. Add the two keys as secrets (2 min)
In the repo, go to **Settings → Secrets and variables → Actions → New repository secret** and add:

| Name | Value |
|---|---|
| `TELEGRAM_BOT_TOKEN` | the token from BotFather |
| `GEMINI_API_KEY` | the key from Google |

### 5. Your friend presses Start (1 min)
Send your friend the bot link (`t.me/<your_bot_username>`). He opens it and presses **Start**. **He has to be the first person to do this**, because the first person to press Start becomes the bot's owner.

### 6. Turn it on (2 min)
1. In the repo, open the **Actions** tab. If asked, click **I understand my workflows, go ahead and enable them**.
2. Click **dog-bot** on the left, then **Run workflow**, then **Run workflow** again.
3. Within about a minute, your friend gets a welcome message plus any dogs that match right now. From then on it runs by itself every 15 minutes.

---

## Using it (for your friend)
- **Alerts arrive on their own.** 🐶 means a full match. 🤔 means it fits but something is missing (usually the price or exact age), so it's worth asking the seller.
- **Saw a dog on Facebook?** Forward or copy the post text, or send a screenshot. The bot answers within about 15 minutes, on its next run.
- `/status` shows whether each website is working.

## If something breaks
- **A source stops working** (for example, a site blocks bots or changes its design): after about 3 hours of failures, the bot sends a ⚠️ message. The other sources keep running.
- **To see what happened on a run:** go to the Actions tab and click any run. The log shows each source, how many listings it found, and which alerts went out.
- **"Permission denied" when saving state:** go to Settings → Actions → General → Workflow permissions, choose **Read and write**, and save.

## Changing what it looks for
Edit `dogbot/config.py`: breeds, budgets, max age and websites are all at the top. Commit the change and the next run uses it.

## Notes
- Facebook groups aren't scanned automatically. Facebook blocks bots and can ban the account, which is why forwarding exists.
- `state.json` is the bot's memory: which listings it has already seen and fingerprints of dogs it has sent. Phone numbers are stored only as scrambled hashes. Deleting the file makes the bot treat everything as new.
- On Gemini's free tier, Google may use the text it reads to improve its models. These are public listings anyway.
