## Randomness Testing Undergraduate Challenge
This repository contains all the necessary materials to play the randomness testing challenge. This is an interactive lab where students analyze flawed random number genrators using statistical tests.

### Requirements
- Python 3.9 or newer, with Tkinter
- Pillow: `pip install pillow`

### How to run
1. Clone or download the whole repository.
2. Open a terminal in the repository's root folder (the app loads files from there).
3. Run `python rng_learning_app_updated.py` (use `python3` on macOS or Linux).

### How to complete the challenge
1. Read **Guidelines.pptx** for background on the challenge and tests (this may require downloading, if viewing on remote repository).
2. Follow the app and enter your analysis in the response boxes. Each analysis takes about 5 minutes.
3. Click **Download all responses (.txt)** before closing the app.
4. Email the file to palanga@wpi.edu and/or bswheeler@wpi.edu for grading.

**Note:** When reading results, a p-value below 0.01 fails a test. A pass does not prove a sequence is random.

### Repository contents
- `rng_learning_app_updated.py`: The challenge app
- `nist_tests.py`: Simplified, educational versions of the NIST tests (not official NIST code)
- `Guidelines.pptx`: PowerPoint that discusses challenge format and test background. Start here.
- `NISTCodeExplanation.pdf`: Optional NIST suite instructions for further learning. **Not required**
- `Generators/`: Python code for the flawed generators
- `PseudorandomNumbers/`: Bitstreams to test
