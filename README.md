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
| **Automatic start** | Optional. Turns itself on when everyone has been gone for some hours, or is far from home. |
| **Welcome home** | Turns itself off when everyone is home. |
| **Arrival lights** | After dark, lights come on when someone gets close to home. This one works even when House Sitter is off. |

Times are different every day. You can switch each part off, and leave out whatever you don't have.

## Install

You need Home Assistant 2025.8 or newer.

**With the Marketplace** (recent Home Assistant)

The Marketplace is HACS, now built into Home Assistant.

1. Go to **Settings > Marketplace** and search for **House Sitter**. If you don't see Marketplace in Settings, use the HACS steps below. The first time, Home Assistant asks you to connect a GitHub account: it shows a code to enter on GitHub.
2. Open **House Sitter** and choose **Install**.
3. Choose **Restart Home Assistant**.

**With HACS** (older Home Assistant)

1. Open HACS and search for **House Sitter**.
2. Open it and choose **Download**.
3. Restart Home Assistant.

**If the search doesn't find it**, add it by link: `https://github.com/aclure/ha-house-sitter`. In the Marketplace, choose **Add from link**. In HACS, open the three-dot menu, choose **Custom repositories** and pick the type **Integration**. Then carry on from step 2.

**By hand:** copy the folder `custom_components/house_sitter` into the `custom_components` folder next to your `configuration.yaml`, then restart Home Assistant.

**Then add it:** go to **Settings > Devices & services > Add integration** and choose **House Sitter**. The page appears in the left menu for administrators.

## Set it up

1. Open **House Sitter** in the left menu.
2. Choose your lights, TVs, doors, cameras and people. Under **Cameras**, turn on **All cameras** to watch every camera with its own motion or person sensor, and check the ones to leave out. Or leave it off and add cameras one at a time.
3. Press **Save**.
4. Turn on the switch at the top when you leave, or let the [automatic start](#start-by-itself) do it.

The page shows today's times and what has happened recently. For dashboards and automations, use the entity `switch.house_sitter`.

## Start by itself

Turn on **Automatic start** on the page if you want House Sitter to come on when you forget. It is off at first.

1. Under **People**, choose everyone who lives in the house. It only starts when **all** of them are away.
2. Under **Start**, choose a time, a distance, whichever comes first, or only both together.
3. Set the hours, the distance from home, or both. It starts out at 24 hours or 100 miles (or kilometers, as set in Home Assistant).
4. Under **Welcome home**, choose the same people, so House Sitter turns itself off when you are back.
5. Press **Save**. Under **Notifications**, choose who gets a message when it starts.

- Each person needs a phone or another tracker in Home Assistant, set under **Settings > People**. The distance also needs the location turned on in the Home Assistant app on each phone.
- Everyone must be far away for 10 minutes before it starts, so one wrong position doesn't set it off.
- If you turn House Sitter off while everyone is away, it stays off until someone has been home.
- If Home Assistant doesn't know where someone is, it doesn't start.
- Guests and children without a phone aren't seen. Leave it off, or turn House Sitter off, when someone stays behind.

## Add a Google TV

House Sitter controls a TV through a *remote* in Home Assistant. For a TV or streaming box with Google TV or Android TV, the **Android TV Remote** integration makes that remote. For a Fire TV, see [Add a Fire TV](#add-a-fire-tv).

1. Turn the TV on. Connect it to the same network as Home Assistant.
2. In Home Assistant, go to **Settings > Devices & services**. If the TV is already shown under **Discovered**, choose **Add** there and go to step 4.
3. Choose **Add integration**, search for **Android TV Remote**, and enter the TV's IP address. You can find it on the TV in the network settings.
4. A code appears on the TV. Type it in Home Assistant.
5. Open **House Sitter** in the left menu, choose **Add a TV**, and pick the new TV under **TV remote**.
6. Under **Things to play**, add links. A link to one video starts playing, for example `https://www.youtube.com/watch?v=...`. `https://www.youtube.com` and `netflix://` open the app, and the **App buttons** then start something.
7. Press **Save**, then **Try it now** and watch the TV. Each press tries the next thing on the list.

Give the TV a fixed IP address in your router, so Home Assistant can still find it later.

**If the TV can't be turned on while it sleeps:** add the **Wake on LAN** integration with the TV's MAC address (also in the TV's network settings). It makes a button. Choose that button under **Wake it with**.

## Add a Fire TV

Fire TV works through the **Android Debug Bridge** integration. **This has not been tried on a real Fire TV yet.** Please open an issue to say how it goes.

1. On the Fire TV, open **Settings > My Fire TV > Developer options** and turn on **ADB debugging**. If **Developer options** is missing, select **About** and press the button seven times.
2. Find the IP address under **Settings > My Fire TV > About > Network**.
3. In Home Assistant, go to **Settings > Devices & services > Add integration**, search for **Android Debug Bridge**, and enter that IP address. Leave the other boxes as they are.
4. The Fire TV asks whether to allow the connection. Tick **Always allow** and choose **OK**.
5. Open **House Sitter** in the left menu, choose **Add a TV**, and pick the Fire TV's remote under **TV remote**.
6. Under **Things to play**, add app names: `com.netflix.ninja` for Netflix, `com.amazon.firetv.youtube` for YouTube, or `com.amazon.firebat` for Prime Video.
7. Press **Save**, then **Try it now** and watch the TV.

ADB gives full control of the Fire TV to whoever you allow, so only accept the question when you are adding it yourself. Only one device can be connected this way at a time. If the TV drops off the network when it is off, turn on **Display & Sounds > Power Controls > Voice Commands When TV Screen is Off**, if your model has it.

## App buttons

Netflix and other apps open on a menu. House Sitter then presses buttons for you, just like someone with the remote, to choose a profile and start something. Each app has two boxes on the page:

- **App** says which app the buttons are for. It must be the same text as under **Things to play**, such as `netflix://`. Put commas between several. End with `*` to match everything that starts with it, such as `https://www.youtube.com/playlist*`.
- **Buttons to press** is the list of buttons, in order, with a comma between each.

### What you can write in Buttons to press

| Write | What happens |
|---|---|
| `WAIT 5` | Waits 5 seconds. Apps need time to open, so start with one |
| `OK`, `UP`, `DOWN`, `LEFT`, `RIGHT` | Presses that button once. Skipped if something is already playing |
| `DOWN 3` | Presses it 3 times |
| `DOWN 0-2` | Presses it 0, 1 or 2 times, picked at random, so it isn't the same title every day |
| `DPAD_CENTER`, `DPAD_UP`, `DPAD_DOWN`, `DPAD_LEFT`, `DPAD_RIGHT` | The same as `OK` and the arrows, but pressed even if something is playing |
| `BACK`, `HOME`, `MEDIA_PLAY`, `CHANNEL_UP` and others | Always pressed. See the [list of buttons](https://www.home-assistant.io/integrations/androidtv_remote/#remote) |

The longest wait is 120 seconds, and a button can be pressed up to 20 times in one step.

### What is filled in for you

**Netflix:** `WAIT 18, DPAD_CENTER, WAIT 7, DPAD_DOWN 0-2, DPAD_RIGHT 0-4, WAIT 1, DPAD_CENTER, WAIT 7, DPAD_CENTER, WAIT 2, MEDIA_PLAY`

1. `WAIT 18`: Netflix opens and shows the profiles.
2. `DPAD_CENTER`: OK, which picks the profile that is highlighted. A profile with a PIN won't work.
3. `WAIT 7`: the home screen loads.
4. `DPAD_DOWN 0-2, DPAD_RIGHT 0-4`: moves to a random title.
5. `WAIT 1, DPAD_CENTER`: opens that title.
6. `WAIT 7, DPAD_CENTER`: presses **Play**.
7. `WAIT 2, MEDIA_PLAY`: if it was already playing, the last OK paused it. This starts it again.

**YouTube:** `WAIT 12, DPAD_CENTER, WAIT 7, DPAD_CENTER, WAIT 2, MEDIA_PLAY`

YouTube only sometimes asks who is watching. The first OK picks the profile, or starts the first recommended video if it didn't ask. The second OK starts the video if the first one didn't. `MEDIA_PLAY` makes sure it isn't left paused. There are no arrow presses, so it can't land on **Like**.

**YouTube TV** has buttons filled in too, but they haven't been tested. Watch the TV the first time you use them.

### Make your own

1. Open the app with your TV remote and write down each button you press until something plays, and how long each screen takes.
2. Write them in **Buttons to press**, with a `WAIT` after every step that loads a new screen. Add a few extra seconds, because a TV that was just turned on is slower.
3. Press **Save**, then **Try it now**, and watch the TV.
4. If it stops too early or picks the wrong thing, make the `WAIT` before that step longer.

House Sitter can't see the screen. If the app opens on a different screen than usual, the buttons can land on something else, such as **Like** or **Subscribe**. Use as few arrow presses as you can. A link to one video or playlist needs no buttons at all, so it is the safest choice.

House Sitter only knows that something is playing if you choose a **Player** for the TV. The *Android Debug Bridge* or *Google Cast* integration can provide one. A Fire TV already has one. Without it, every button is pressed. Some apps also say they are playing while they show a preview on their menu. Use the `DPAD_` names for those.

## Choose an AI

The AI is optional. Without one, you get a message with a picture for all movement. With one, an AI looks at each picture first, and you only hear about things worth checking. Choose it on the House Sitter page under **AI for the cameras**.

| | Local AI (Ollama) | Online AI (Claude) |
|---|---|---|
| **Your pictures** | Stay at home | Are sent to Anthropic |
| **Cost** | None, but needs a fairly powerful computer that is always on | You pay Anthropic for what you use |
| **Without internet** | Keeps working | Stops working |

You can choose a **Backup AI** too. It is used when the first one doesn't answer. If neither answers, you get the message anyway.

### Local: Ollama

**1. Pick a model.** It must be one that can see pictures. A bigger model makes fewer mistakes but needs a better computer.

| Model | Download | Good for |
|---|---|---|
| `gemma3:4b` | 3.4 GB | A graphics card with 6 GB of memory or more |
| `gemma3:12b` | 8.2 GB | A graphics card with 12 GB of memory or more |
| `qwen3-vl:8b` | 6.2 GB | A graphics card with 10 GB of memory or more |

The graphics card sizes are rough guides. Without a graphics card a model still works, but one picture can take minutes. More choices: [models that can see pictures](https://ollama.com/search?c=vision).

**2. Install Ollama** from [ollama.com/download](https://ollama.com/download) on a computer that is always on.

**3. Download the model.** Open a terminal (PowerShell on Windows) on that computer and type:

```
ollama pull gemma3:4b
```

To try it, type `ollama run gemma3:4b "Say hello"`. You should get an answer.

**4. Let Home Assistant reach it.** Ollama only listens to its own computer at first. Set `OLLAMA_HOST` to `0.0.0.0:11434`:

- **Windows:** quit Ollama from the taskbar. Open Settings, search for *environment variables*, choose **Edit environment variables for your account**, add `OLLAMA_HOST` with the value `0.0.0.0:11434`, and start Ollama again. If Windows asks about the firewall, allow private networks only.
- **Mac:** run `launchctl setenv OLLAMA_HOST "0.0.0.0:11434"` in Terminal, then restart Ollama.
- **Linux:** run `sudo systemctl edit ollama.service`, add the two lines below, save, then run `sudo systemctl daemon-reload` and `sudo systemctl restart ollama`.

  ```ini
  [Service]
  Environment="OLLAMA_HOST=0.0.0.0:11434"
  ```

Ollama has no password, so never open this port to the internet. To check it, open `http://<address of that computer>:11434` in a browser on another device. It should say *Ollama is running*.

**5. Add it to Home Assistant.** Go to **Settings > Devices & services > Add integration**, search for **Ollama**, and enter that same address.

**6. Add an AI task.** On the Ollama page there, choose **Add AI task** and pick your model. Don't keep the model that is filled in: it can't see pictures.

**7. Choose it in House Sitter** under **AI that checks the pictures**, and press **Save**.

### Online: Claude

1. Sign in or sign up at the [Anthropic console](https://console.anthropic.com). This is separate from a Claude.ai subscription.
2. Add a way to pay on the [plans page](https://console.anthropic.com/settings/plans).
3. Create a key on the [API keys page](https://console.anthropic.com/settings/keys). Keep it secret, like a password.
4. In Home Assistant, go to **Settings > Devices & services > Add integration**, search for **Anthropic**, and paste the key.
5. Open **House Sitter**, choose the Claude AI task under **AI that checks the pictures**, and press **Save**. If none is listed, choose **Add AI task** on the Anthropic page first.

Every picture that is checked costs a little. Busy cameras add up, so watch the [cost page](https://console.anthropic.com/settings/cost) at first, and raise **Wait between alerts from one camera** if needed.

Other AIs that make an *AI task* in Home Assistant and accept pictures, such as Google Gemini or OpenAI, can be chosen the same way.

## Good to know

- **TVs** need a remote entity. See [Add a Google TV](#add-a-google-tv) or [Add a Fire TV](#add-a-fire-tv). **Things to play** can also be an app name such as `com.netflix.ninja`, but on Google TV many apps don't open that way at the moment, so use links there. Leave the list empty to just turn the TV on and off.
- **A TV for the night:** add it to the list and choose the daytime TV under **On all night, after this TV**. It comes on 3 minutes after that TV goes off, and goes off 3 minutes before that TV comes on again.
- **Lights** go off after the last daytime TV does. Turn that off to use your own bedtime.
- **Bedtime** must be before midnight. No lights are switched between midnight and sunrise.
- **A light you turn on yourself** after bedtime will be turned off again if it is on the list. Tell anyone who stays there.
- **Camera pictures** are saved in your media folder under `house_sitter`, at most 60 for each camera. If you choose an AI, pictures are sent to it. See [Choose an AI](#choose-an-ai).
- **Phone notifications** show the picture in the Home Assistant app.
- Your settings are stored only in your own Home Assistant.

This helps, but it is not an alarm system. Don't rely on it as your only protection. Try it for an evening before you travel.

## Something doesn't work

- **No page in the menu:** only administrators see it. Check that the integration was added, then reload the page.
- **A device does nothing:** look at **Recent activity** on the page. Failed actions are listed there.
- **More detail:** turn on debug logging for the integration under **Settings > Devices & services > House Sitter**.

## Remove it

1. Go to **Settings > Devices & services > House Sitter**, open the three-dot menu and choose **Delete**. The page and the switch disappear.
2. Remove **House Sitter** in the Marketplace or HACS, or delete the folder `custom_components/house_sitter`, then restart Home Assistant.

Saved camera pictures stay in your media folder under `house_sitter` until you delete them.

## License

[MIT](LICENSE)
