# Macro Journal

A free, beginner-friendly Streamlit app for discretionary macro traders to
run a daily cross-asset screen, write pre-event trade memos, and keep a
risk-tracked trade log. Everything is saved as plain files, so you can put
your own record on GitHub.

> **Disclaimer:** This project is for education and journaling only. It is
> not financial advice. Trading involves risk of loss.

## What it does
- **Dashboard:** your results first, then the detail. Four headline numbers sit at the top (net return, average R, win rate, max drawdown). Below them are widgets you can choose and reorder: account growth, net daily P&L bars, a win-rate ring, a profit factor gauge, a discipline score radar, a daily results calendar, return by instrument, a cumulative comparison across instruments, drawdown, R-result distribution and recent trades. Your layout is remembered.
- **Get started checklist:** a short guide on the dashboard for first-time users. It disappears once you have saved notes, a memo, a trade and a post-mortem.
- **Daily Screen:** 10Y TIPS real yield, 2Y/10Y Treasuries, S&P 500, gold futures and the dollar index as cards and charts, plus notes for FedWatch odds and COT positioning.
- **Memo Builder:** a guided form that saves a trade memo (thesis, what is priced in, cross-asset check, trade plan, invalidation) and lets you add a post-mortem after the event. You can attach chart screenshots (for example from TradingView) when writing a memo, and add 'after' screenshots later. Images are shrunk automatically.
- **Trade Log:** records each trade and calculates its R-multiple (profit divided by the amount risked).
- **Portfolio:** a clean public-facing page with your key stats and all your memos.

Want to see the dashboard before you have any trades? Switch on **Preview with demo data** in the sidebar. The demo numbers are made up and are never saved.

## How to use it (step by step)
1. Install [Python](https://www.python.org/downloads/) (3.9 or newer).
2. Click **Use this template** or **Fork** on GitHub to get your own copy, then download it.
3. Open a terminal in the project folder and run:
   ```
   pip install -r requirements.txt
   streamlit run app.py
   ```
4. Your browser opens the app. Start in **Daily Screen**, then write your first memo before the next major event (FOMC, CPI, NFP).
5. After the event, add a post-mortem. Log the trade in **Trade Log**.
6. Save your work to GitHub: `git add .`, `git commit -m "Add memo"`, `git push`.

## Hosting it online with saved data (Streamlit Community Cloud + Supabase)
By default the app saves to files on your computer. Streamlit's free hosting erases files on restart, so for a hosted version the app can save to a free Supabase database instead.

1. **Create a Supabase project** at supabase.com (free plan). Choose any name and region.
2. **Create the tables:** in Supabase open **SQL Editor > New query**, paste the contents of `supabase_setup.sql`, and click **Run**.
3. **Copy your keys:** open **Project Settings > API**. Copy the **Project URL** and the **secret** key (or the legacy **service_role** key). Never use the publishable/anon key. Keep the secret key private.
4. **Deploy:** at share.streamlit.io choose **New app**, pick your GitHub repo, and set the main file to `app.py`.
5. **Add secrets:** in the app's **Settings > Secrets**, paste the following with your own values (see `.streamlit/secrets.toml.example`):
   ```
   owner_password = "choose-a-long-password"

   [supabase]
   url = "https://YOUR-PROJECT-ID.supabase.co"
   key = "YOUR-SECRET-KEY"
   ```
6. Open your app. Visitors see a read-only view (Dashboard, Daily Screen, Portfolio). Open **Owner login** in the sidebar and enter your password to add memos and trades.

If Supabase keys are set but `owner_password` is missing, the app stays locked for everyone, so strangers can never edit your data.

## Where your data is saved
Chart screenshots: running locally, they are saved in `memos/images/` and linked inside each memo file, so they show up when the memo is viewed on GitHub. Pushing them to a public repo makes them public. Hosted with Supabase, they are stored in the `memo_images` table.

Running locally: memos go in `memos/` and trades in `data/trade_log.csv`. These files only reach GitHub when you commit and push them, so keep your real record in your own personal repo, not a public template.
Hosted with Supabase: everything is saved in your database and survives restarts.

## Change the look
Colours live in `style.py` and `.streamlit/config.toml`. Change a hex code there and the whole app updates.

## Data sources
- FRED (Federal Reserve Bank of St. Louis): yields and S&P 500
- Yahoo Finance via `yfinance`: gold futures and the dollar index (personal use)

## License
MIT. See the `LICENSE` file.
