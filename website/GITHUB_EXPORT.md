# SPOT website source snapshot

Source revision: `9d4f8597f40517bd8382b93a297940d9fe0883c7`

This source snapshot includes the web client, Worker API, model files, local database migrations,
and the associated camera and Python code in the website repository.
Run `npm ci` followed by `npm run dev` for local development or `npm run build` to build the
website and Worker. See `README.md` for project details.

A GitHub copy does not update the deployed site. Hosting identity, credentials, live database
records, and untracked local files are excluded. The export contains the current source snapshot
without the original Git history. Local Python variants may require their separately listed
dependencies and a local device configuration.

Excluded tracked files:
- `.openai/hosting.json`
- `public/porcupine-ml-python.zip`
- `public/spot-python-api.zip`
- `public/wander-prediction-python.zip`
- `video-docs/시스템구조도.png`
- `video-docs/탐지_기준값별_성능.png`
- `video-docs/화면_변화_순서.png`
