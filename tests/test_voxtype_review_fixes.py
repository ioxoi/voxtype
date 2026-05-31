import importlib
import sys
import types
import unittest


def _install_evdev_stub():
    ecodes = types.SimpleNamespace(
        EV_KEY=1,
        KEY_RIGHTALT=100,
        KEY_LEFTSHIFT=42,
        KEY_A=30,
        KEY_B=48,
        KEY_C=46,
        KEY_D=32,
        KEY_E=18,
        KEY_F=33,
        KEY_G=34,
        KEY_H=35,
        KEY_I=23,
        KEY_J=36,
        KEY_K=37,
        KEY_L=38,
        KEY_M=50,
        KEY_N=49,
        KEY_O=24,
        KEY_P=25,
        KEY_Q=16,
        KEY_R=19,
        KEY_S=31,
        KEY_T=20,
        KEY_U=22,
        KEY_V=47,
        KEY_W=17,
        KEY_X=45,
        KEY_Y=21,
        KEY_Z=44,
        KEY_0=11,
        KEY_1=2,
        KEY_2=3,
        KEY_3=4,
        KEY_4=5,
        KEY_5=6,
        KEY_6=7,
        KEY_7=8,
        KEY_8=9,
        KEY_9=10,
        KEY_SPACE=57,
        KEY_ENTER=28,
        KEY_TAB=15,
        KEY_DOT=52,
        KEY_COMMA=51,
        KEY_SLASH=53,
        KEY_APOSTROPHE=40,
        KEY_MINUS=12,
        KEY_BACKSLASH=43,
        KEY_SEMICOLON=39,
        KEY_LEFTBRACE=26,
        KEY_RIGHTBRACE=27,
        KEY_EQUAL=13,
        KEY_GRAVE=41,
        BUS_USB=3,
    )
    evdev = types.SimpleNamespace(
        ecodes=ecodes,
        InputDevice=object,
        UInput=object,
        list_devices=lambda: [],
    )
    sys.modules["evdev"] = evdev
    return ecodes


def _install_audio_stubs():
    sys.modules["numpy"] = types.SimpleNamespace()
    sys.modules["sounddevice"] = types.SimpleNamespace()
    scipy_signal = types.SimpleNamespace(resample_poly=lambda audio, up, down: audio)
    sys.modules["scipy"] = types.SimpleNamespace(signal=scipy_signal)
    sys.modules["scipy.signal"] = scipy_signal


class VoxTypeReviewFixesTest(unittest.TestCase):
    def setUp(self):
        self.ecodes = _install_evdev_stub()
        _install_audio_stubs()
        sys.modules.pop("voxtype", None)
        sys.modules.pop("voxtype_typer", None)

    def test_desktop_session_uses_launcher_env(self):
        voxtype = importlib.import_module("voxtype")

        session = voxtype._desktop_session_from_env({
            "VOXTYPE_DESKTOP_USER": "alice",
            "VOXTYPE_DESKTOP_UID": "1234",
        })

        self.assertEqual(session.user, "alice")
        self.assertEqual(session.uid, 1234)
        self.assertEqual(session.runtime_dir, "/run/user/1234")
        self.assertEqual(session.home, "/home/alice")

    def test_desktop_session_falls_back_to_sudo_user(self):
        voxtype = importlib.import_module("voxtype")

        session = voxtype._desktop_session_from_env({
            "SUDO_USER": "bob",
            "SUDO_UID": "2345",
        })

        self.assertEqual(session.user, "bob")
        self.assertEqual(session.uid, 2345)
        self.assertEqual(session.runtime_dir, "/run/user/2345")
        self.assertEqual(session.home, "/home/bob")

    def test_transcription_logging_omits_text_without_debug(self):
        voxtype = importlib.import_module("voxtype")

        message = voxtype._transcription_log_message(
            "secret dictated content",
            "en",
            0.91,
            debug=False,
        )

        self.assertNotIn("secret dictated content", message)
        self.assertIn("chars=23", message)
        self.assertIn("lang=en", message)

    def test_transcription_logging_includes_text_with_debug(self):
        voxtype = importlib.import_module("voxtype")

        message = voxtype._transcription_log_message(
            "debug dictated content",
            "en",
            0.91,
            debug=True,
        )

        self.assertIn("debug dictated content", message)

    def test_german_keymap_contains_umlauts_and_eszett(self):
        typer = importlib.import_module("voxtype_typer")
        keymap = typer._build_keymap_de()

        for ch in "äöüÄÖÜß":
            self.assertIn(ch, keymap)
