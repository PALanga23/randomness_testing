## Randomness Testing Undergraduate Challenge
This repository contains all the necessary materials to play the randomness testing challenge. Teams should write their analysis in a separate document and send it to the challenge managers (palanga@wpi.edu and/or bswheeler@wpi.edu) for review and grading. It is expected that the setup of the NIST test suite (as outlined in NISTCodeExplanation) will take ~5 minutes and that each trial/analysis will take 5-10 minutes depending on analysis type and familiarity with Python if applicable. Teams should first follow the NIST setup explanation document, then use the Guidelines document for necessary background information about each test. 

### The directory structure is as follows:
- (Optional) **NISTCodeExplanation** Explains how to utilize the NIST code suite to perform the tests on the provided pseudorandom numbers.
    - If you want to run the NIST code suite, C will need to be installed
- **PseudorandomNumbers** contains the generated random numbers to test with the NIST code suite.
- **ECE576_LangaWheeler_FinalReport.pdf** The team's final report.
- **LetsGetRandomAudioExplanation.mp3** The audio recording detailing how to run the game. [Stored Here] (https://github.com/PALanga23/randomness_testing/blob/main/LetsGetRandomAudioExplanation.mp3)

### Prerequisites 
If choosing to run the NIST test suite on the provided bitstreams, you will need a way to compile and run C code.

### Running the learning app
The interactive app (`LetsGetRandom.py`) requires Python 3 with `tkinter`. Its other third-party dependency is listed in `requirements.txt`. Keep `requirements.txt` and `nist_tests.py` in the same folder as the app. The flawed generators are built into the app.

1. Open a terminal and go to that folder.
2. Install the dependencies:

   ```
   python -m pip install -r requirements.txt
   ```

3. Start the app:

   ```
   python LetsGetRandom.py
   ```

On macOS or Linux, you may need to use `python3` instead of `python`.

**If installation fails with `externally-managed-environment`** (macOS or Linux), create and activate a virtual environment, then repeat steps 2 and 3:

```
python3 -m venv .venv
source .venv/bin/activate
```

**If `tkinter` is missing,** it cannot be installed from `requirements.txt`. On Ubuntu or Debian, run `sudo apt install python3-tk`. With Homebrew Python on macOS, run `brew install python-tk`. On Windows, make sure "tcl/tk and IDLE" is selected in the Python installer.
