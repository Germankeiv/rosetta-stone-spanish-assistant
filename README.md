# Rosetta Stone Spanish Practice Assistant

A small Windows-friendly study companion with a floating, always-on-top LED panel in the upper-right corner.

## What it does

- Compare a reference Spanish phrase with your own typed answer.
- Explain missing, extra, and replaced words after a typing attempt.
- Show **CORRECT**, **ALMOST**, or **TRY AGAIN** in the floating LED.
- Optionally ignore accent marks when comparing (you can switch this off to check accents).
- Optionally recognize your spoken Spanish answer and place the transcription in the answer box.
- Save your practice count, text-match accuracy, and streak locally in `progress.json`.
- Show or hide the floating LED panel; the larger panel can display a longer explanation.
- Choose from four color themes (Midnight, Ocean, Forest, and Sunset), select a font, and adjust floating-panel opacity. Preferences are saved locally in `settings.json`.
- Enter a multiple-choice Spanish question and its options, preview a study prompt in a separate window, and open ChatGPT. If the lesson site blocks clipboard use, read the prompt and type the question manually. You can enter an explanation in the app to display it in the floating LED.

**Important:** the displayed percentage is a local text similarity/match estimate, not an official Rosetta Stone grade. This app does not access Rosetta Stone's private lesson data, read the screen, auto-complete activities, or submit anything. For typing practice, enter the reference phrase yourself so the local checker can point out word differences. For multiple-choice practice, the app shows a prompt preview and opens ChatGPT; if copying is unavailable, manually type the question and choices into ChatGPT. Review its explanation and enter it in the app if you want it shown in the floating LED. ChatGPT's answer is a study suggestion, not a guaranteed answer key—check the lesson context.

## Requirements

- Windows 10/11
- Python 3.10 or newer
- Tkinter (included with most standard Windows Python installers)

Voice input is optional and requires an internet connection for Google speech recognition.

## Run it

1. Download or clone this repository.
2. Double-click `run.bat`.
3. The main practice window and small LED panel will open. The LED stays above other windows and starts near the top-right corner of your display.
4. Enter the reference phrase and your attempt, then click **CHECK MY ANSWER**.

## Optional microphone setup

Open Command Prompt in this folder and run:

```bash
python -m pip install -r requirements.txt
```

Then click **SPEAK ANSWER** in the app. If Windows cannot find a microphone, check Windows microphone permissions and your default input device.

## Progress and privacy

Your progress is stored only in the local `progress.json` file beside the app. Appearance preferences are stored locally in `settings.json`. The app does not send typed answers or progress anywhere. Optional speech recognition sends microphone audio to Google's recognition service through the SpeechRecognition library; use typed answers if you do not want that.

## Troubleshooting

- If the window does not open, install Python from python.org and enable **Add Python to PATH** during setup.
- If `tkinter` is missing, rerun the Python installer and include **tcl/tk and IDLE**.
- Voice input is optional; the text checker works without extra packages.
