# plugin-libgourou

A [Stavrobot](https://github.com/skorokithakis/stavrobot) plugin that wraps the [libgourou](https://github.com/SamuelMarks/libgourou) CLI binaries to let the assistant register Adobe devices and download DRM-free EPUBs from ACSM files.

## What it does

- **Register an Adobe device** — authenticates with Adobe's ACS server using your Adobe ID and activates a virtual device, storing the credentials locally.
- **Download a DRM-free EPUB** — fulfills an ACSM file against Adobe's server, downloads the book, and strips the ADEPT DRM, producing a plain EPUB you can read anywhere.

## Installation

Tell Stavrobot to install `https://github.com/askholme/plugin-libgourou`

## Usage

### `register_device`

Registers a virtual Adobe device using your Adobe ID credentials. You only need to do this once. The device credentials are stored in `.adept/` inside the plugin directory and reused for subsequent downloads.

**Parameters:**
- `email` — your Adobe ID email address
- `password` — your Adobe ID password

### `download_book`

Downloads a DRM-free EPUB from an ACSM file. Requires a registered device (run `register_device` first).

**Parameters:**
- `acsm_file` — the `.acsm` file provided by your ebook retailer
