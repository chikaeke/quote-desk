# Quote Desk

Edit quotations and proforma invoices instead of retyping them in Word.

Upload an old PDF or Word quotation once. The app reads the items, addresses, dates, bank details, letterhead and
signature, saves the company details as a profile, and gives you a live editor with a real PDF preview.

- Switch between Quotation and Proforma Invoice (the proforma carries a number)
- Add rows and columns; totals, VAT, discount and advance are calculated for you
- Terms, closing paragraph, N:B note and sign-off can each be switched off
- Download as PDF or Word, choose font and paper size

Run it:

    pip install -r requirements.txt
    streamlit run app.py

Test it:

    pytest

Stage 1 keeps the profile in `data/local/` on the computer running the app. Stage 2 moves it to online accounts.
