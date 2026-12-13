# Testing workflow B: step-by-step walkthrough (press this, expect that)

Works with or without a Gemini key. Without a key the app uses its built-in incidents, so everything below still applies. Start the server (`python manage.py runserver`) and open http://127.0.0.1:8000 in a private window.

Use `DEBUG=True` locally. Wait about 4 seconds between pressing **Start** buttons (that is the anti-spam cooldown).

## 1. Landing page and guest try
1. Open `/`. **Expect:** headline "Spot the scam before you click.", a sample email, three numbered red flags that mark themselves one by one, two buttons.
2. Press **Try one incident now**. **Expect:** an incident page labelled "Practice run, nothing is saved".
3. Press **Phishing**. **Expect:** a list of red-flag checkboxes and a confidence selector appear; **Submit answer** becomes enabled.
4. Tick one box. **Expect:** a "Where did you see it?" box opens under it.
5. Press **Submit answer**. **Expect:** "Your result" with a score, a verdict banner, a "Where it was" list, "Learn more" cards and a **Create a free account** button.

## 2. Sign up
1. Press **Create a free account**. **Expect:** two-column page with the sample email on the left.
2. Type `ab` in Username. **Expect:** after a moment, "Use 3 to 30 letters, numbers or . _ + -".
3. Type `testlearner1`. **Expect:** green "Available".
4. Fill Full name `Test Learner`, password `Zx9!kqLmPw44` twice. Leave the privacy box **unticked** and press **Create account**. **Expect:** the form stays with an error on the privacy checkbox.
5. Tick the privacy notice (leave the research box unticked) and submit. **Expect:** you land on the dashboard saying "Hello, Test Learner".

## 3. Dashboard
**Expect:** four KPI cards (zeros / dashes), five incident rows, **Daily mission** card with a title and "+40 XP", an empty **Your skills** radar, "Where you slip" empty state, "Recent activity" empty state. The sidebar shows rank **Recruit**, "0 XP", "0 in a row", and **Start incident** with "Next up: Email".

## 4. Email incident (mail client)
1. Press **Start** on **Email Phishing**. **Expect:** the overlay "Preparing your incident" flashes, then a mail client.
2. Press **Show original headers**. **Expect:** a dark block with Return-Path, Received from, SPF, DKIM, DMARC (red `fail` / green `pass`). The button text changes to "Hide original headers".
3. Hover over the blue button in the email. **Expect:** the real address appears in a status bar at the bottom-left of the mail (on a phone, tap it; it never navigates).
4. If the email has an attachment you see a paperclip chip with the file name.
5. Press **Legitimate**. **Expect:** the flag list disappears; a "Why do you trust it?" box shows.
6. Press **Phishing** again, tick **every** box, write nothing, press **Submit answer**.
7. **Expect on the review page:** a score well below a perfect one (typically under 70), at least one "False alarm" row, "Caught"/"Missed" rows with a mono-font **Look for** line showing the exact detail.
8. Type in **Ask the Analyst**: "Why was the sender suspicious?" and press **Ask**. **Expect:** an answer from Gemini, or (offline) the most relevant training card.

## 5. The other four mock apps
For each, press **Start** from the dashboard (wait 4 s between):
| Type | Press | Expect |
|---|---|---|
| Voice | the green phone button | The call screen shrinks and the conversation appears as chat bubbles |
| Deepfake | (none) | A video tile with "Weak connection", the caller's name, live captions below |
| QR code | **Scan code** | The phone shows "claims to open" and "would actually open" with the real host highlighted |
| Social | hover the link preview | The real address appears under the thread |

Answer each with Phishing and at least one flag so you get a score.

## 6. Genuine messages
1. Set `PG_LEGIT_RATE=1` in `.env`, restart, start an email incident.
2. Choose **Legitimate** and submit. **Expect:** "Right call: this was genuine", a green "Why this one was genuine" section with trust signals, high score.
3. Start another, choose **Phishing**, tick a flag. **Expect:** "Wrong call", a score of **0**.
4. Set it back to `0.2`.

## 7. Progress
After a few incidents: sidebar XP grows and the rank changes (Analyst at 150 XP). Streak counts consecutive scores of 70 or more. Finish the mission shown on the dashboard. **Expect:** a green "Daily mission complete: +40 XP" message; the card says "Complete. Bonus XP added." and it never pays twice in a day.

## 8. Library, leaderboard, certificate
1. **Training library**: 59 cards grouped by attack type, each with a source link. Search "QR". **Expect:** matching cards.
2. **Leaderboard**: only usernames. **Expect:** you appear once you have finished an incident; tabs **Skill** and **XP** switch the ranking.
3. **Certificate** before finishing all five types: a requirements list with what is missing.
4. Finish all five types with an average of at least 70 (play types again to raise your best). **Expect:** "You earned your certificate", **Download PDF** and **Open verification page**.
5. Open the PDF. **Expect:** your name, score, a QR code. Scan it or open the verification link in a private window. **Expect:** "This certificate is genuine". Change one character in the URL. **Expect:** "We could not verify this certificate".
6. Try a name in Urdu (Settings > Name on certificate) and download again. **Expect:** the name renders correctly, not as boxes.

## 9. Research path
1. Create a second account `researcher1` and **tick** "Include my anonymised results in the research study".
2. **Expect:** straight to "Baseline check". Submit without answering everything. **Expect:** an error and nothing saved. Answer all 10, pick a confidence 1 to 5, submit. **Expect:** dashboard.
3. Finish all five types. **Expect:** a blue "Take the final check" banner on the dashboard.
4. Press it, answer all 10. **Expect:** "Your learning result" with before, after and change, plus each answer explained.
5. Press **Continue to the short survey**, submit with every item answered. **Expect:** the certificate page.

## 10. Instructor and research export
1. In a terminal: `python manage.py make_instructor testlearner1`.
2. Reload as `testlearner1`. **Expect:** **Instructor** appears in the sidebar.
3. Create a class named "Demo class". **Expect:** a 6-character code (no O, 0, I or 1).
4. In Settings as `researcher1`, enter that code and save. **Expect:** the member appears on the class page with progress, before/after and certificate status.
5. Press **Results CSV**. **Expect:** one row per incident for `researcher1` only (opted in), `participant` is a 12-character code, no names or usernames.
6. As a superuser open `/instructor/research/`. **Expect:** paired t-test with n, t, p, Cohen's d; average score by type; most missed flags; "Where incidents came from"; survey means.
7. As a normal student open `/instructor/`. **Expect:** a 404 page.

## 11. Settings, security and cleanup
1. Settings: change the role, untick "Show my username on the leaderboard", save. **Expect:** "Settings saved" and you vanish from the leaderboard.
2. Log out, then enter a wrong password 5 times. **Expect:** "Too many failed attempts. Wait 15 minutes and try again."
3. Settings > **Delete my account** with the right password and confirm. **Expect:** back on the landing page, message "Your account and all its data were deleted", login no longer works.

## 12. Look and feel
* Press the sun icon in the sidebar: light theme; reload: it stays.
* Press the speaker icon: sound effects off; reload: stays off. The music button starts or stops background music.
* Narrow the window to 390 px: the sidebar becomes a top bar with a menu button, nothing scrolls sideways.
* Press Tab repeatedly: every control shows an ember outline.
* Visit `/nope/`: a styled 404 page.
