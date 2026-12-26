"""End-to-end tests for the 5-step Jarvis Assistant."""

import unittest

from jarvis_assistant.jarvis import JarvisAssistant
from jarvis_assistant.step4_executor import PhoneEmulatorExecutor


class TestJarvisFiveSteps(unittest.TestCase):
    def setUp(self) -> None:
        self.emulator = PhoneEmulatorExecutor()
        self.jarvis = JarvisAssistant(executor=self.emulator)

    def test_step1_low_voice_agc_boost(self) -> None:
        quiet_samples = [100, -200, 500, -500]
        boosted = self.jarvis.audio.boost_low_voice(quiet_samples)
        self.assertGreater(max(abs(s) for s in boosted), 3000)
        self.assertLessEqual(max(abs(s) for s in boosted), 32767)

    def test_steps_1_to_4_broken_english_open_gemini_and_ask(self) -> None:
        resp = self.jarvis.process_text("pls um open gemni ask wether today")
        self.assertEqual(resp.normalized.corrected_text, "open gemini and ask weather today")
        self.assertEqual(resp.intent.action, "open_and_ask")
        self.assertEqual(resp.intent.target, "gemini")
        self.assertEqual(resp.intent.query, "weather today")
        self.assertTrue(resp.execution.success)
        self.assertEqual(self.emulator.current_app, "gemini")
        self.assertEqual(self.emulator.typed_buffer, "weather today")

    def test_steps_1_to_4_short_setting_command(self) -> None:
        resp = self.jarvis.process_text("wifi on")
        self.assertEqual(resp.normalized.corrected_text, "turn on wifi")
        self.assertTrue(resp.execution.success)
        self.assertTrue(self.emulator.settings["wifi"])

    def test_step5_diagnose_and_learn_from_failure(self) -> None:
        # First attempt fails because 'zomato' is not installed
        fail_resp = self.jarvis.process_text("open zomato")
        self.assertFalse(fail_resp.execution.success)
        self.assertEqual(fail_resp.execution.error_code, "APP_NOT_FOUND")
        self.assertIsNotNone(fail_resp.diagnosis)

        # Teach Jarvis the correction so it doesn't fail again
        self.jarvis.teach_correction("zomato", "chrome")

        # Second attempt succeeds automatically
        ok_resp = self.jarvis.process_text("open zomato")
        self.assertTrue(ok_resp.execution.success)
        self.assertEqual(self.emulator.current_app, "chrome")

    def test_calculate_play_and_search(self) -> None:
        calc_resp = self.jarvis.process_text("calculate 25 * 4")
        self.assertTrue(calc_resp.execution.success)
        self.assertEqual(self.emulator.current_app, "calculator")
        self.assertIn("100", self.emulator.typed_buffer)

        play_resp = self.jarvis.process_text("play lofi beats")
        self.assertTrue(play_resp.execution.success)
        self.assertEqual(self.emulator.current_app, "youtube")

        search_resp = self.jarvis.process_text("search python tutorials")
        self.assertTrue(search_resp.execution.success)
        self.assertEqual(self.emulator.current_app, "chrome")

    def test_wake_word_whatsapp_youtube_and_smart_call(self) -> None:
        # Custom assistant name + wake word
        self.jarvis.normalizer.set_assistant_name("vijay")
        r1 = self.jarvis.process_text("Hey Vijay, open YouTube Premium")
        self.assertTrue(r1.execution.success)
        self.assertEqual(self.emulator.current_app, "youtube premium")

        # Search & play video
        r2 = self.jarvis.process_text("search video of Code with Harry C programming")
        self.assertTrue(r2.execution.success)
        r3 = self.jarvis.process_text("play that video")
        self.assertTrue(r3.execution.success)
        self.assertIn("Playing:", r3.execution.output or "")

        # WhatsApp chat + type + send
        r4 = self.jarvis.process_text("Hey Vijay, open WhatsApp and open chat of Priyanshu")
        self.assertTrue(r4.execution.success)
        self.assertEqual(self.emulator.active_chat, "Priyanshu")
        self.jarvis.process_text("type Aur bhai kahan hai")
        r5 = self.jarvis.process_text("send it")
        self.assertTrue(r5.execution.success)
        self.assertIn("Sent: 'aur bhai kahan hai'", r5.execution.output or "")

        # Smart contact disambiguation
        r6 = self.jarvis.process_text("call Siddharth")
        self.assertTrue(r6.execution.success)
        self.assertIn("Which siddharth", r6.execution.output or "")
        r7 = self.jarvis.process_text("JNU")
        self.assertTrue(r7.execution.success)
        self.assertIn("Calling Siddharth JNU", r7.execution.output or "")

    def test_heavy_fillers_and_jumbled_words(self) -> None:
        r1 = self.jarvis.process_text("uh um a i o open open whatsapp")
        self.assertEqual(r1.normalized.corrected_text, "open whatsapp")
        self.assertTrue(r1.execution.success)
        self.assertEqual(self.emulator.current_app, "whatsapp")

        r2 = self.jarvis.process_text("ah gemni open")
        self.assertEqual(r2.normalized.corrected_text, "open gemini")
        self.assertTrue(r2.execution.success)
        self.assertEqual(self.emulator.current_app, "gemini")

    def test_hindi_hinglish_commands(self) -> None:
        r1 = self.jarvis.process_text("Mom ko call karo")
        self.assertEqual(r1.normalized.corrected_text, "call mom")
        self.assertTrue(r1.execution.success)
        self.assertIn("Calling Mom", r1.execution.output or "")

        r2 = self.jarvis.process_text("whatsapp kholo")
        self.assertEqual(r2.normalized.corrected_text, "open whatsapp")
        self.assertTrue(r2.execution.success)
        self.assertEqual(self.emulator.current_app, "whatsapp")

        r3 = self.jarvis.process_text("whatsapp khol ke Daya Shankar ko message bhej do ki woh kahan pe hai")
        self.assertTrue(r3.execution.success)
        self.assertEqual(self.emulator.active_chat, "Daya Shankar")

    def test_family_and_developer_shortcuts(self) -> None:
        r1 = self.jarvis.process_text("torch jalao")
        self.assertTrue(r1.execution.success)
        self.assertTrue(self.emulator.settings["flashlight"])

        r2 = self.jarvis.process_text("battery kitna hai")
        self.assertTrue(r2.execution.success)
        self.assertIn("84%", r2.execution.output or "")

        r3 = self.jarvis.process_text("time kya hua hai")
        self.assertTrue(r3.execution.success)
        self.assertIn("Current time is", r3.execution.output or "")

        r4 = self.jarvis.process_text("set timer 25 minutes")
        self.assertTrue(r4.execution.success)
        self.assertIn("25 minutes", r4.execution.output or "")

    def test_global_daily_shortcuts(self) -> None:
        for cmd in (
            "volume up",
            "mute",
            "brightness down",
            "next song",
            "take screenshot",
            "set alarm 7 am",
            "take a selfie",
            "hotspot on",
            "do not disturb",
            "open notifications",
        ):
            resp = self.jarvis.process_text(cmd)
            self.assertTrue(resp.execution.success, f"Failed on: {cmd}")


if __name__ == "__main__":
    unittest.main()
