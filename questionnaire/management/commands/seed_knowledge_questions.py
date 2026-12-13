from django.core.management.base import BaseCommand
from questionnaire.models import KnowledgeQuestion

QUESTIONS = [
    # --- Email phishing ---
    dict(
        attack_type="email", order=1,
        question_text="An email from 'support@yourbank-secure.com' asks you to verify your account within 24 hours or it will be suspended. What is the most reliable way to check if this is legitimate?",
        option_a="Check if the email has your bank's logo",
        option_b="Compare the sender domain exactly against your bank's real, known domain",
        option_c="Check if the email is well written with no spelling errors",
        option_d="Click the link and see if the page looks official",
        correct_option="b",
        explanation="Logos and clean writing are easy to fake or generate. The domain is the one part an attacker cannot fully spoof if you check it character by character against the real one.",
    ),
    dict(
        attack_type="email", order=2,
        question_text="Which of these is the strongest indicator that an email attachment might be malicious?",
        option_a="The file is a PDF",
        option_b="The email was sent during business hours",
        option_c="The sender urgently insists you open the attachment immediately without context",
        option_d="The attachment is large in file size",
        correct_option="c",
        explanation="Urgency paired with pressure to open an unexpected attachment is a classic social engineering pattern, regardless of file type or size.",
    ),
    # --- Voice-based phishing (vishing) ---
    dict(
        attack_type="voice_transcript", order=1,
        question_text="A caller claims to be from your company's IT department and asks you to read out a one-time password (OTP) you just received, to 'verify your identity'. What should you do?",
        option_a="Read it out since IT already knows your account details",
        option_b="Refuse, since legitimate IT staff never need your OTP to verify you",
        option_c="Read only the first 3 digits as a compromise",
        option_d="Ask them to call back later and then read it out",
        correct_option="b",
        explanation="A real OTP is meant to be used only by you, at the moment of login. No legitimate support process ever requires you to read it to someone else.",
    ),
    dict(
        attack_type="voice_transcript", order=2,
        question_text="Which behavior during a phone call is the strongest red flag of a vishing attempt?",
        option_a="The caller has a foreign accent",
        option_b="The caller refuses to let you verify their identity through an official callback number",
        option_c="The call is shorter than 2 minutes",
        option_d="The caller uses formal language",
        correct_option="b",
        explanation="A legitimate caller from a real organization will always allow you to hang up and call back through an official, independently verified number. Refusal to allow this is a major red flag.",
    ),
    # --- Deepfake simulation ---
    dict(
        attack_type="deepfake_sim", order=1,
        question_text="During a video call, a person claiming to be your manager asks for an urgent wire transfer but their video keeps freezing and they avoid turning on audio clearly. What should raise the most suspicion?",
        option_a="The manager is wearing casual clothes",
        option_b="The combination of urgency, avoiding clear verification, and an unusual request",
        option_c="The call was scheduled last minute",
        option_d="The manager is calling from a personal device",
        correct_option="b",
        explanation="Any single detail alone can have an innocent explanation, but urgency combined with avoiding verification and an unusual financial request together is the actual pattern to watch for.",
    ),
    dict(
        attack_type="deepfake_sim", order=2,
        question_text="What is the safest response if you suspect a video or voice call might be an AI-generated deepfake impersonation?",
        option_a="Proceed with the request but ask them to repeat it twice",
        option_b="Verify independently through a separate, previously known channel before acting",
        option_c="Ask them a question only the real person would know, based on what they say back",
        option_d="Trust it if the voice sounds exactly right",
        correct_option="b",
        explanation="Independent verification through a channel the impersonator does not control (a separate known phone number, in-person confirmation) is the only reliable defense against deepfake impersonation.",
    ),
    # --- QR code phishing ---
    dict(
        attack_type="qr_code", order=1,
        question_text="You see a QR code on a flyer offering a 'free prize', with no other context about who posted it. What is the safest action?",
        option_a="Scan it, since QR codes cannot carry malicious content",
        option_b="Scan it but do not enter any information on the resulting page",
        option_c="Avoid scanning it, or preview the destination URL first if your device supports that",
        option_d="Scan it only if the flyer looks professionally printed",
        correct_option="c",
        explanation="A QR code can encode any URL, including malicious ones, and there is no way to know the destination just by looking at the code itself or the flyer's design quality.",
    ),
    dict(
        attack_type="qr_code", order=2,
        question_text="After scanning a QR code, your phone shows a preview link that is a shortened URL you don't recognize, unrelated to the business shown on the sign. What does this most likely indicate?",
        option_a="The QR code is just using a standard tracking service",
        option_b="This is a normal, safe pattern for all QR codes",
        option_c="A likely mismatch between the claimed destination and the actual destination, a common phishing sign",
        option_d="The QR code is outdated and needs to be rescanned",
        correct_option="c",
        explanation="A shortened or unrelated destination URL, especially one that doesn't match the business context, is one of the clearest signs the QR code may be leading somewhere malicious.",
    ),
    # --- Angler / social media phishing ---
    dict(
        attack_type="social_media", order=1,
        question_text="You post a complaint about a product on social media. Within minutes, an account claiming to be that company's 'support team' messages you asking you to click a link and 'verify your order' off-platform. What is the biggest red flag?",
        option_a="The account replied very quickly",
        option_b="The account is asking you to move off the official platform to a link they control",
        option_c="The account has a profile picture",
        option_d="The account replied in the same language as your post",
        correct_option="b",
        explanation="Legitimate brand support accounts, especially verified ones, rarely need to move you off-platform immediately, and doing so is a common tactic to get you onto a fake site outside the platform's own protections.",
    ),
    dict(
        attack_type="social_media", order=2,
        question_text="Which of these is the most reliable way to check if a company's social media support account is genuine?",
        option_a="Check if the account has a profile picture matching the brand's logo",
        option_b="Check if the account name contains the company's name",
        option_c="Verify the account is the same one linked directly from the company's official, known website",
        option_d="Check how many followers the account has",
        correct_option="c",
        explanation="Logos, names, and follower counts can all be copied or faked cheaply. Verifying through a link on the company's own official website is the only reliable check.",
    ),
]


TARGET_POSITIONS = ["c", "a", "d", "b", "a", "d", "b", "c", "d", "a"]


def balanced(questions):
    """Move each correct option to a planned letter so the right answer is not always b or c."""
    out = []
    for i, q in enumerate(questions):
        q = dict(q)
        letters = ["a", "b", "c", "d"]
        opts = {l: q[f"option_{l}"] for l in letters}
        src, dst = q["correct_option"], TARGET_POSITIONS[i % len(TARGET_POSITIONS)]
        opts[src], opts[dst] = opts[dst], opts[src]
        for l in letters:
            q[f"option_{l}"] = opts[l]
        q["correct_option"] = dst
        out.append(q)
    return out


class Command(BaseCommand):
    help = "Seeds the fixed pre/post knowledge assessment questions (idempotent)"

    def handle(self, *args, **options):
        created_count = 0
        for q in balanced(QUESTIONS):
            _, created = KnowledgeQuestion.objects.update_or_create(
                attack_type=q["attack_type"], order=q["order"], defaults=q
            )
            if created:
                created_count += 1

        self.stdout.write(self.style.SUCCESS(
            f"Seeded {len(QUESTIONS)} knowledge questions ({created_count} newly created)."
        ))
