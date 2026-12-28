![House Sitter](docs/logo.png)

# House Sitter for Home Assistant

Makes an empty house look lived in, and keeps an eye on it while you are away. Everything is set up on its own **House Sitter** page in the left menu. There are no files to edit.

![The House Sitter page](docs/page.jpg)

## What it does

| | While House Sitter is on |
|---|---|
| **Lights** | After dark, outdoor lights come on and indoor lights go on and off at random. At bedtime they go off one by one. |
| **TVs** | A TV comes on in the morning, changes to something else during the day and goes off at night. Another TV, such as one in a bedroom, can take over and stay on until morning. |
| **Doors** | Doors are locked when you leave, and again whenever one is left unlocked. A door that is standing open is left alone. |
| **Cameras** | When something moves you get a picture. With an AI, you only hear about things worth checking. |
| **Welcome home** | Turns itself off when everyone is home. |
| **Arrival lights** | After dark, lights come on when someone gets close to home. This one works even when House Sitter is off. |

Times are different every day. You can switch each part off, and leave out whatever you don't have.

## Install

You need Home Assistant 2025.8 or newer.

**With HACS**

1. Open HACS, then the three-dot menu, then **Custom repositories**.
2. Paste `https://github.com/aclure/ha-house-sitter`, choose the type **Integration**, and add it.
3. Find **House Sitter** and download it.
4. Restart Home Assistant.

**By hand:** copy the folder `custom_components/house_sitter` into the `custom_components` folder next to your `configuration.yaml`, then restart Home Assistant.

**Then add it:** go to **Settings > Devices & services > Add integration** and choose **House Sitter**. The page appears in the left menu for administrators.

## Set it up

1. Open **House Sitter** in the left menu.
2. Choose your lights, TVs, doors, cameras and people.
3. Press **Save**.
4. Turn on the switch at the top when you leave.

The page shows today's times and what has happened recently. For dashboards and automations, use the entity `switch.house_sitter`.

## Add a Google TV

House Sitter controls a TV through a *remote* in Home Assistant. For a TV or streaming box with Google TV or Android TV, the **Android TV Remote** integration makes that remote. Fire TV devices don't work with it.

1. Turn the TV on. Connect it to the same network as Home Assistant.
2. In Home Assistant, go to **Settings > Devices & services**. If the TV is already shown under **Discovered**, choose **Add** there and go to step 4.
3. Choose **Add integration**, search for **Android TV Remote**, and enter the TV's IP address. You can find it on the TV in the network settings.
4. A code appears on the TV. Type it in Home Assistant.
5. Open **House Sitter** in the left menu, choose **Add a TV**, and pick the new TV under **TV remote**.
6. Under **Things to play**, add links. A link to one video starts playing, for example `https://www.youtube.com/watch?v=...`. `https://www.youtube.com` and `netflix://` only open the app.
7. Press **Save**.

Give the TV a fixed IP address in your router, so Home Assistant can still find it later.

**If the TV can't be turned on while it sleeps:** add the **Wake on LAN** integration with the TV's MAC address (also in the TV's network settings). It makes a button. Choose that button under **Wake it with**.

## Good to know

- **TVs** need a remote entity. This was made for the *Android TV Remote* integration, see [Add a Google TV](#add-a-google-tv). **Things to play** can also be an app name such as `com.netflix.ninja`, but many apps don't open that way at the moment, so use links. Leave the list empty to just turn the TV on and off.
- **A TV for the night:** add it to the list and choose the daytime TV under **On all night, after this TV**. It comes on 3 minutes after that TV goes off, and goes off 3 minutes before that TV comes on again.
- **Lights** go off after the last daytime TV does. Turn that off to use your own bedtime.
- **Bedtime** must be before midnight. No lights are switched between midnight and sunrise.
- **A light you turn on yourself** after bedtime will be turned off again if it is on the list. Tell anyone who stays there.
- **Camera pictures** are saved in your media folder under `house_sitter`, at most 60 for each camera. If you choose an AI, pictures are sent to it. A local one, such as Ollama with a model that can see pictures, keeps them at home.
- **Phone notifications** show the picture in the Home Assistant app.
- Your settings are stored only in your own Home Assistant.

This helps, but it is not an alarm system. Don't rely on it as your only protection. Try it for an evening before you travel.

## Something doesn't work

- **No page in the menu:** only administrators see it. Check that the integration was added, then reload the page.
- **A device does nothing:** look at **Recent activity** on the page. Failed actions are listed there.
- **More detail:** turn on debug logging for the integration under **Settings > Devices & services > House Sitter**.

## Remove it

1. Go to **Settings > Devices & services > House Sitter**, open the three-dot menu and choose **Delete**. The page and the switch disappear.
2. Remove **House Sitter** in HACS, or delete the folder `custom_components/house_sitter`, then restart Home Assistant.

Saved camera pictures stay in your media folder under `house_sitter` until you delete them.

## License

[MIT](LICENSE)
