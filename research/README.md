# Offline experiments

Run the commands in [the experiment notes](../docs/) from the repository root. The experiments import the same visual reader used by playback. The shipped player does not import this directory. The original pilot entry points remain in `scripts/`.

Run `scripts/test.sh` after local setup for the Python and .NET suites. No desktop window opens.

## Replaying a trial

Keep recordings, captions and manifests together. Generate visual predictions before scoring. Use the original selection and include empty predictions. A changed recording, mismatched window or conflicting reference is a failed comparison.

New decoder and JEPA runs use `data/decoder/v2` and `data/jepa/v2`. Run `.venv/bin/python scripts/visual_cache.py` before decoder comparisons. [JEPA](../docs/jepa.md) takes the saved attention crops as its input. It can replay a historical crop set independently of changes to playback.

Keep the adjacent `.meta` files with generated scores and crops. They identify input hashes and the exact output bytes. If a cache is missing metadata or fails validation, preserve any earlier results separately and repeat its collection or preparation step. Candidate scores use exclusive creation. Archive the old scores directory before collecting a new set. Never copy metadata onto historical results.
