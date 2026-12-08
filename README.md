Wrist.Hive gift posts for the website

Wrist.Hive sells rings, bracelets and chocolates in Sargodha. The website takes one idea from the shop and turns it into posts for LinkedIn, X and Instagram. Each draft comes with the same square picture so you can review the words and the gift together.

On Windows, open PowerShell in the wristhive-website folder and use Python 3.10 or later to run these commands.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open the address shown in PowerShell. Choose New post and describe the product and the occasion. For a birthday post, try “Show our rings and invite customers to message us for sizes.” Include the price if you want customers to see it in the caption.

You can try the local writer before you connect Gemini. When you're ready to use Gemini, press Ctrl+C to stop the website and run these commands in the same window. Enter your Google AI Studio key when PowerShell asks for it.

```powershell
$key = Read-Host 'Google AI Studio key' -AsSecureString
$env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new('', $key).Password
.\.venv\Scripts\python.exe app.py
```

Gemini writes the captions and picks the gift and colours. The site draws the picture, and you can swap it for a shop photo before you approve the posts.

Use the tabs on the review page to read the caption for each platform. If a caption sounds too formal, you can ask Gemini to rewrite it before you approve the posts. After approval, choose a date in Pakistan time or return to the calendar when you know the date. The calendar saves your plan on this computer until you're ready to post from the shop's account.

Under Evaluation results, you can see how each writer handled the same ten ideas from the shop. All 30 captions in the saved offline test passed. The checks cover the product, the shop's voice, the length and the invitation to the customer. In the evaluation folder, runs.json holds the drafts and scores.csv lists the results for each post.
