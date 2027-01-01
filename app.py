import json
import logging
import os
import re
import shutil
import subprocess
import urllib.request
from datetime import date
from pathlib import Path
from types import NoneType

import requests
from dotenv import load_dotenv
from humanize import naturaldelta
from PIL import Image, ImageOps, UnidentifiedImageError
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

load_dotenv()


def downloadItem(directory, event, event_object, type):
    if event_object is not None:
        picture_name = str(f"{directory}/{event}_{type}.webp")
        urllib.request.urlretrieve(
            event_object, picture_name
        )  # save as event-background.png or whatever
    else:
        link_path = os.path.join(
            f"{directory}", f"{event}_{type}.webp"
        )  # build path where symlink will live
        target_path = os.path.relpath(
            f"{type}_fallback.webp", start=f"{directory}"
        )  # calculate correct path to fallback image
        try:
            os.symlink(target_path, link_path)
        except FileExistsError:
            pass


idcounter = 0  # define variable for usage for each slack block having a unique id

updated_ongoing_folders = set()

ongoing_dir = Path("ongoing")  # represent rel path ongoing as ongoing_dir
current_ongoing_folders = {  # if p = dir add folder name to set
    p.name for p in ongoing_dir.iterdir() if p.is_dir()
}

stati = ["upcoming", "ongoing", "ended"]  # plural of status (this is not true)

os.remove("blocks.json")
with open("blocks.json", "w") as f:
    f.write("[")  # create file and close when done


for numbers in range(
    len(stati)
):  # for all possible stati... it will dump into three seperate folders, convenient!
    payload = {"status": stati[numbers]}
    r = requests.get(
        "https://hackclub.com/api/v1/events", params=payload
    )  # get list of all hack club events
    with open(
        f"events_{stati[numbers]}.json", "w"
    ) as event_storage:  # object to be dumped into events.json
        json.dump(
            r.json(), event_storage, indent=6
        )  # dump r.json into event_storage (representing the json file)

    data = json.loads(r.text)  # convert json data to python object

    # for each EVENT within a given stati (eg. for all upcoming events, then for all oncoming events... etc...)
    for event_object in data["data"]:
        directory = f"{stati[numbers]}/{event_object['slug']}"

        if os.path.isdir(directory):
            print(
                f"{event_object['slug']} ({stati[numbers]}) already exists! No new download made :)"
            )
        else:
            os.makedirs(
                directory, exist_ok=True
            )  # make folder for each event to hold pictures and whatnot. if exists, do nothing

            downloadItem(
                directory, event_object["slug"], event_object["logoUrl"], "logo"
            )
            try:
                image_url = event_object.get("background", {}.get("imageUrl"))
                if image_url:
                    downloadItem(
                        directory,
                        event_object["slug"],
                        event_object["background"]["imageUrl"],
                        "background",
                    )
                else:
                    link_path = os.path.join(
                        f"{directory}", f"{event_object['slug']}_background.webp"
                    )
                    target_path = os.path.relpath(
                        "background_fallback.webp", start=f"{directory}"
                    )
                    try:
                        os.symlink(target_path, link_path)
                    except FileExistsError:
                        pass
            except KeyError:
                os.symlink(
                    "background_fallback.webp",
                    f"{directory}/{event_object['slug']}_background.webp",
                )

            try:
                tile_background = Image.open(
                    f"{directory}/{event_object['slug']}_background.webp"
                ).convert(
                    "RGBA"
                )  # open image (background), .convert("RGBA") preserves transparrency
                tile_logo = Image.open(
                    f"{directory}/{event_object['slug']}_logo.webp"
                ).convert("RGBA")  # open image (logo)
                tile = tile_background.copy()

                logo_max_width = int(
                    tile_background.width * 0.5
                )  # logo can't be more than 50% of background
                logo_max_height = int(tile_background.height * 0.5)
                tile_logo = ImageOps.contain(
                    tile_logo, (logo_max_width, logo_max_height)
                )  # resize according to above

                x = (
                    tile_background.width - tile_logo.width
                ) // 2  # prepare to center logo horizontally
                y = (
                    tile_background.height - tile_logo.height
                ) // 2  # prepare to center logo horizontally

                tile.paste(
                    tile_logo, (x, y), tile_logo
                )  # paste logo on background, centered. adding ,tile_logo uses it as the transparrency mask to keep it transparrent.
                tile.save(f"{directory}/{event_object['slug']}_tile.webp")

                os.remove(f"{directory}/{event_object['slug']}_background.webp")
                os.remove(f"{directory}/{event_object['slug']}_logo.webp")

            except (UnidentifiedImageError, OSError):
                os.symlink(
                    "tile_fallback.webp",
                    f"{directory}/{event_object['slug']}_tile.webp",
                )
            finally:
                print(
                    f"{event_object['slug']} ({stati[numbers]}) resource download, completed!"
                )

        if (
            numbers == 1
        ):  # TODO this is embarrassingly inefficient, especially the try/l.replace
            with open("blocks.json", "a") as f:
                l = """{
                "type": "card",
                "block_id": "EVENT",
                "title": {
                "type": "mrkdwn",
                "text": "EVENT",
                "verbatim": false
                },
                "subtitle": {
                "type": "mrkdwn",
                "text": "END_STRING",
                "verbatim": false
                },
                "hero_image": {
                "type": "image",
                "image_url": "IMAGE_URL",
                "alt_text": "EVENT logo"
                },
                "body": {
                "type": "mrkdwn",
                "text": "DESCRIPTION",
                "verbatim": false
                },
                "actions": [
                {
                "type": "button",
                "text": {
                "type": "plain_text",
                "text": "Go To Channel",
                "emoji": false
                },
                "action_id": "ID",
                "url": "SLACK_URL"
                },
                {
                "type": "button",
                "text": {
                "type": "plain_text",
               "text": "Start Now",
                "emoji": false
                },
                "style": "primary",
                "action_id": "SECONDID",
                "url": "WEBSITE_URL"
                }
                ]
                }"""
                idcounter += 1
                updated_ongoing_folders.add(event_object["slug"])
                try:
                    l = l.replace("EVENT", event_object["slug"])

                    year, month, day = map(
                        int, event_object["endDate"].split("-")
                    )  # apply int, split into individual vars
                    end_date = date(year, month, day)  # create date object out of them
                    today = date.today()  # ...
                    difference = end_date - today
                    end_string = f"Ends in {naturaldelta(difference)} ({end_date})"

                    l = l.replace("END_STRING", end_string)
                    l = l.replace(
                        "IMAGE_URL",
                        f"{os.getenv('IMAGES_FOLDER_ROOT')}{event_object['slug']}/{event_object['slug']}_tile.webp",
                    )  # TODO currently only exposes ongoing as base url: group all event types into one folder before splitting into ongoing etc
                    if event_object["description"] != NoneType:
                        if len(event_object["description"]) < 201:
                            l = l.replace(
                                "DESCRIPTION",
                                event_object["description"].replace("\n", "\\n"),
                            )
                        else:
                            l = l.replace(
                                "DESCRIPTION",
                                event_object["description"].replace(
                                    "\n", "\\n"
                                )[:197]+"...",
                            )
                    l = l.replace("SLACK_URL", event_object["slackUrl"])
                    l = l.replace("SECONDID", str(idcounter))
                    l = l.replace("WEBSITE_URL", event_object["url"])

                    finished = l + ",\n"
                    f.write(finished)
                except Exception:
                    logging.exception("Exception occured")  # noqa

                event_storage.close()  # close the file

to_delete = current_ongoing_folders - updated_ongoing_folders
for slug in to_delete:
    shutil.rmtree(ongoing_dir / slug)
    print(
        f"deleted {slug}! it was not present in the latest (ongoing only for now!) event update."
    )

with open("blocks.json", "a") as f:
    f.write("]")

# delete the comma before the last ] which causes an error because json expects another value
with open("blocks.json", "r") as f:
    content = f.read()

content = re.sub(r",\s*\]$", "\n]", content)

with open("blocks.json", "w") as f:
    f.write(content)

with open("blocks.json", "r", encoding="utf-8") as f:
    blocks = json.load(f)

view = {"type": "home", "blocks": blocks}

subprocess.Popen(
    ["tailscale", "funnel", f"{os.getenv('ONGOING_IMAGES_ROOT')}"]
)  # run command in background

# initializes your app with your bot token and socket mode handler
app = App(token=os.getenv("SLACK_BOT_TOKEN"))


@app.command("/programs")
def link_to_app_home(ack, body, logger, respond):
    ack()
    logger.info(body)
    respond(
        blocks=[
            {
                "type": "section",
                "text": {
                    "type": "plain_text",
                    "text": "hi! click below to check out all the currently running programs :)",
                },
            },
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "Open Programs Page"},
                        "style": "primary",
                        "url": "slack://app?team=T0266FRGM&id=A0CBY31F3A9&tab=home",
                    }
                ],
            },
        ]
    )


@app.event("app_home_opened")
def update_home_tab(client, event, logger):
    try:
        client.views_publish(user_id=event["user"], view=view)
    except Exception as e:  # noqa BLE0001
        logger.error(f"Error publishing home tab: {e}")


@app.event("message")
def handle_message_events(body, logger):
    logger.info(body)


if __name__ == "__main__":
    SocketModeHandler(app, os.getenv("SLACK_APP_TOKEN")).start()


# the below example material is commented out for informative purposes
# @app.message("hello") # listens to incoming messages that contain hello
# def message_hello(message, say): # say() sends a message to the channel where the event was truggered
#    # create section w/ text and button
#    say(
#            blocks=[
#                {
#                    "type": "section",
#                    "text": {"type": "mrkdwn", "text": f"Hey there <@{message['user']}>!"},
#                    "accessory": {
#                        "type": "button",
#                        "text": {"type": "plain_text", "text": "Click Me"},
#                        "action_id": "button_click"
#                        }
#                    }
#                ],
#            text=f"Hey there <@{message['user']}>!" # fallback/accessibility
#            )
#
# @app.action("button_click")
# def action_button_click(body, ack, say):
#    # acknowledge the action https://docs.slack.dev/tools/bolt-js/concepts/acknowledge/
#    ack()
#    say(f"<@{body['user']['id']}> clicked the button")

# start app
