# Front-end review by a reviewing agent (23 Dec 2026)

A second agent walked the whole app in a browser (laptop and phone), as an owner and as a staff person, and talked with the builder in a side chat. Console errors: none. Staff could not reach any owner page or any amount.

## Fixed during the review (local commits on `main`, not pushed)
- Studio lead could not lead any video job (every video workflow failed on step 1): job description fixed. **Existing real companies keep the old job description**; sample companies were patched.
- Loading text before the app starts; padding on several cards; darker green buttons (contrast); 404 card; account menu fits at 700 px; `/register` for a logged-in user.
- Login: email check; password hint; Join page: way back, password hint; password boxes got the right `autocomplete`.
- Wallet shows work names; wait steps in new runs read in plain words; plurals in the weekly look; zero-sales text.
- Posts: "Make this week's pack" no longer offered for next week; raw `no_material` replaced; text-plan hint in the own-post form.
- Import page on a phone; Machines page heading and padding; "Ask" button is now small and round; "Nobody yet" only without a holder; Home subtitle for staff.
- Own AI limit for today raised to 3000 calls an owner (app setting `owner_calls_a_day`; set it back to 300 when the review is over).

## Open: for Mohit to decide
1. **"Sample company" ticked by default** on the first form (the ready-made form has it unticked).
2. **People skills**: 12 skills exist in data, but there is no picker (free text only).
3. **History / Go back** missing for Lists and for the quote window.
4. **Import**: only "Customers and bills" has a file chooser; the other tabs are paste-only.
5. **Wallet and My work** have no menu link for an owner.
6. After creating a company the owner lands on the Office, not Home with First steps.
7. Phone layout: Office chart/rooms, Control tab strip, Chat Send button above the bottom bar.
8. Weekly charts, chart zoom and price-check cards are not on `/money`.

## Open: smaller
Raw words and repeated numbers in workflow step lists; the Machines page shows setup words (`.env`, `VOICE_PYTHON`); two buttons for "wrong" on one task card; "Try again" on a blocked desk; Hinglish answer forgot an earlier fact; floating button naming (Ask / Chat); "Start" buttons for media workflows; duplicate API calls on load; Settings tab jump on the Posts page; the Staff Home still shows some counts (no amounts).

## Not covered by the reviewer
Media workflows (no media worker), Nikhil's texts and Copy buttons, own-post "Add on probation" (exam limit), price-check cards, low-credit stop, two tabs, expired session.
