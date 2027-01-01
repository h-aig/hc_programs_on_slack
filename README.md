**HC Programs on Slack**

A mirror of the [Programs Page](https://hackclub.com/programs) on Slack using [Block Kit](https://docs.slack.dev/block-kit/)!

<img width="2414" height="1886" alt="image" src="https://github.com/user-attachments/assets/eda144cb-a12a-420a-9e40-04c855f00632" />
(GIF soon)

## Quick Start: 
Navigate to the Slack if you're eligible and search "HC Programs". It may have (testing) appended.

## Features:
- List of ongoing events
- Navigation buttons to go to the website or the slack channel
- Image tile for each event composed using [pilllow](https://pypi.org/project/pillow/)
##### Slash Commands:
- /programs -- presents you with a button to take you to the Programs Page

## Dev
You'll need:
- python 3.12+ 
- [uv](https://docs.astral.sh/uv/getting-started/installation/)

the rest is a mystery until i finish this

## Decisions I made
- I use [tailscale funnel](https://tailscale.com/docs/features/tailscale-funnel) to expose the images to the web so Slack can grab them instead of hosting them somewhere because it's easier, it's faster for iteration and I'm lazy
- Currently running on [nest!](nest.hackclub.com). It uses about 30mb RAM. I checked once.
- These are the only interesting decisions I have made so far

## AI Usage
- Very minimal. Mostly used to debug, and even then that's primarily been debugging outside of the editor (trying to get this to run on the VPS)
