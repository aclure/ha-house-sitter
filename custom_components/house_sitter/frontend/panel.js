// The House Sitter page in the left menu.
const LS = ["light", "switch"];
const ent = (domain, multiple = false) => ({ entity: { multiple, filter: { domain } } });
const num = (min, max, unit) => ({ number: { min, max, mode: "box", unit_of_measurement: unit } });
const clock = { time: { no_second: true } };
const byDay = (tv) => !tv.night_after;

// The sensors of the same device: person detection if it works, otherwise motion.
const cameraSensors = (hass, camera) => {
  const device = hass.entities[camera]?.device_id;
  if (!device) return [];
  const all = Object.values(hass.entities).filter((entity) => entity.device_id === device && !entity.hidden && entity.entity_id.startsWith("binary_sensor.")).map((entity) => entity.entity_id);
  const person = all.filter((id) => /person|human|people/.test(id));
  if (person.some((id) => hass.states[id]?.state !== "unavailable")) return person;
  return person.concat(all.filter((id) => ["motion", "occupancy"].includes(hass.states[id]?.attributes.device_class)));
};
// The cameras on the list and all others, each once although many have several streams.
const allCameras = (hass, items) => {
  const listed = items.filter((item) => item.camera);
  const key = (id) => hass.entities[id]?.device_id || id;
  const used = new Set(listed.map((item) => key(item.camera)));
  const poor = (id) => /low|medium|sub|insecure|package/.test(id);
  return [...listed, ...Object.keys(hass.states).filter((id) => id.startsWith("camera.") && !hass.entities[id]?.hidden)
    .sort((a, b) => poor(a) - poor(b) || a.localeCompare(b))
    .filter((id) => !used.has(key(id)) && used.add(key(id)))
    .map((camera) => ({ camera, sensors: cameraSensors(hass, camera) }))];
};
const nameOf = (hass, id) => hass.states[id]?.attributes.friendly_name || id;

const SECTIONS = [
  {
    key: "lights", icon: "mdi:lightbulb-group", title: "Lights",
    text: "After dark, indoor lights go on and off at random. At bedtime everything goes off one by one.",
    form: [
      ["indoor", "Indoor lights", ent(LS, true)],
      ["outdoor", "Outdoor lights", ent(LS, true), "Stay on from dark until bedtime"],
      ["max_on", "Most indoor lights on at once", num(1, 20)],
      ["chance", "Chance of a change every 10 minutes", num(5, 100, "%")],
      ["follow_tv", "Go off after the last TV", { boolean: {} }, "If you have no TV below, the bedtime is used"],
      ["bedtime", "Earliest bedtime", clock],
      ["bedtime_window", "Bedtime varies by up to", num(0, 180, "min")],
    ],
  },
  {
    key: "tv", icon: "mdi:television", title: "TVs",
    text: "Turns a TV on in the morning, changes what's on during the day and turns it off at night. Another TV can take over until morning.",
    add: "Add a TV", main: "remote",
    fresh: { things: [], start: "10:00:00", start_window: 60, stop: "22:00:00", stop_window: 60, change_every: 30, night_after: null, change_for: 120, wake: null, player: null },
    item: [
      ["remote", "TV remote", ent("remote")],
      ["things", "Things to play", { text: { multiple: true } }, "Links, such as a video or https://www.youtube.com. On a Fire TV, app names such as com.netflix.ninja. One is picked at random each time"],
      ["night_after", "On all night, after this TV (optional)", ent("remote"), "Comes on when that TV goes off and stays on until morning. That TV must be on this list too"],
      ["start", "Earliest time on", clock, "", byDay],
      ["start_window", "Time on varies by up to", num(0, 180, "min"), "", byDay],
      ["stop", "Earliest time off", clock, "", byDay],
      ["stop_window", "Time off varies by up to", num(0, 180, "min"), "", byDay],
      ["change_every", "Change about every", num(5, 240, "min")],
      ["change_for", "Stop changing after at most", num(10, 720, "min"), "Then it stays on what it is showing", (tv) => tv.night_after],
      ["wake", "Wake it with (optional)", ent(["button", "script"]), "Only for a TV that can't be turned on while it sleeps, for example a Wake on LAN button"],
      ["player", "Player that shows if it is playing (optional)", ent("media_player"), "The app buttons below stop once something plays. A Fire TV finds its own"],
    ],
    extra(panel, item) {
      const said = el("span", { className: "said" });
      return [el("button", { className: "try", textContent: "Try it now", onclick: async () => {
        if (!item.remote) return;
        if (!panel._bar.hidden) { said.textContent = "Save your changes first."; return; }
        try {
          const { thing } = await panel._hass.callWS({ type: "house_sitter/try", remote: item.remote });
          said.textContent = thing ? `Opening ${thing}. Watch the TV for a minute.` : "Turning the TV on.";
        } catch (err) { said.textContent = err.message || "That did not work."; }
      } }), said];
    },
  },
  {
    key: "apps", icon: "mdi:remote-tv", title: "App buttons",
    text: "Some apps, such as Netflix, open on a menu. These buttons are pressed after the app opens, to choose a profile and start something.",
    add: "Add an app", main: "app", fresh: { app: "", keys: "WAIT 15, OK" },
    item: [
      ["app", "App", { text: {} }, "The same text as under Things to play, or several with commas. End with * to match everything that starts with it"],
      ["keys", "Buttons to press", { text: { multiline: true } }, "Separate with commas. WAIT 5 waits 5 seconds. DOWN 0-2 presses 0, 1 or 2 times at random"],
    ],
  },
  {
    key: "doors", icon: "mdi:lock", title: "Doors",
    text: "Locks these doors when House Sitter starts, and again whenever one is left unlocked.",
    add: "Add a door", main: "lock", fresh: { sensor: null },
    item: [
      ["lock", "Lock", ent("lock")],
      ["sensor", "Door sensor (optional)", ent("binary_sensor"), "The lock is left alone while this shows the door open"],
    ],
    form: [
      ["delay", "Lock after", num(1, 60, "min")],
      ["retry", "If it doesn't lock, try again every", num(5, 240, "min")],
    ],
  },
  {
    key: "ai", store: "cameras", icon: "mdi:creation", title: "AI for the cameras",
    text: "Optional. An AI looks at each picture, so you only hear about things worth checking. It can run at home or online.",
    form: [
      ["ai_task", "AI that checks the pictures", ent("ai_task"), "Leave empty to be told about all movement"],
      ["ai_backup", "Backup AI (optional)", ent("ai_task"), "Used when the first one does not answer"],
    ],
    note(hass, conf) {
      const used = [conf.ai_task, conf.ai_backup].filter(Boolean);
      if (!used.length) return Object.keys(hass.states).some((id) => id.startsWith("ai_task.")) ? "No AI is chosen." : "You have no AI yet. Add one below, then come back and choose it.";
      return used.map((id) => `${hass.states[id]?.attributes.friendly_name || id}: ` + (hass.entities[id]?.platform === "ollama"
        ? "pictures go to your own Ollama server." : "pictures are sent to an online service, unless you run this AI yourself.")).join(" ");
    },
    links: [
      ["Add a local AI (Ollama)", "/config/integrations/dashboard/add?domain=ollama"],
      ["Add Claude (online)", "/config/integrations/dashboard/add?domain=anthropic"],
      ["How to set it up", "https://github.com/aclure/ha-house-sitter#choose-an-ai"],
    ],
  },
  {
    key: "cameras", icon: "mdi:cctv", title: "Cameras",
    text: "Takes a picture when something moves and notifies you. With an AI, chosen above, you only hear about things worth checking.",
    top: [
      ["all_cameras", "All cameras", { boolean: {} }, "Watch every camera in Home Assistant that has a motion or person sensor"],
      ["leave_out", "Check a camera to leave it out", (hass, panel) => ({ select: { multiple: true, mode: "list", options: allCameras(hass, panel._settings.cameras.items).map(({ camera }) => ({ value: camera, label: nameOf(hass, camera) })) } }), "", (conf) => conf.all_cameras],
    ],
    add: "Add a camera", main: "camera", fresh: { sensors: [], note: "" }, noList: (conf) => conf.all_cameras,
    item: [
      ["camera", "Camera", ent("camera")],
      ["sensors", "Its motion or person sensors", ent("binary_sensor", true)],
      ["note", "Hint for the AI (optional)", { text: {} }],
    ],
    form: [
      ["cooldown", "Wait between alerts from one camera", num(0, 60, "min")],
    ],
    note(hass, conf) {
      if (!conf.all_cameras) return "";
      const out = new Set(conf.leave_out || []);
      const blind = allCameras(hass, conf.items).filter((item) => !out.has(item.camera) && !item.sensors?.length).map((item) => nameOf(hass, item.camera));
      return blind.length ? `No motion or person sensor was found for ${blind.join(", ")}. ${blind.length > 1 ? "They" : "It"} can't be watched. To choose a sensor yourself, turn All cameras off, add the camera and its sensor, and turn All cameras on again.` : "";
    },
  },
  {
    key: "auto", icon: "mdi:home-export-outline", title: "Automatic start",
    text: "Turns House Sitter on when everyone has been gone for a while or is far from home, in case you forget.",
    form: [
      ["people", "People", ent("person", true), "Choose everyone who lives here. It only starts when all of them are away"],
      ["when", "Start", { select: { mode: "dropdown", options: [
        { value: "either", label: "After a time or a distance, whichever comes first" },
        { value: "both", label: "Only after both the time and the distance" },
        { value: "time", label: "After a time" },
        { value: "distance", label: "After a distance" },
      ] } }],
      ["hours", "Everyone gone for", num(1, 720, "h"), "", (conf) => conf.when !== "distance"],
      ["distance", "Everyone farther from home than", (hass) => ({ number: { min: 1, max: 10000, mode: "box", unit_of_measurement: hass.config.unit_system.length } }), "Needs phones that share their location with Home Assistant", (conf) => conf.when !== "time"],
    ],
    note(hass, conf, panel) {
      const { settings, active, away_since: away, auto_held: held } = panel._data;
      const home = panel._settings.home, said = [];
      if (!conf.enabled) return "";
      if (!conf.people?.length) return "Choose at least one person, or it won't start.";
      if (!home.enabled || !home.people?.length) said.push("It won't turn itself off again: turn on Welcome home below and choose people there.");
      if (conf.when !== "time") {
        const lost = conf.people.filter((id) => !["home", "unknown", "unavailable"].includes(hass.states[id]?.state) && hass.states[id]?.attributes.latitude === undefined);
        if (lost.length) said.push(`No location for ${lost.map((id) => nameOf(hass, id)).join(", ")}, so the distance can't be used now.`);
      }
      if (settings.auto.enabled && !active && away) {
        said.push(held ? "You turned House Sitter off while everyone is away. It won't start by itself until someone has been home."
          : `Everyone has been away since ${new Date(away).toLocaleString(hass.locale?.language, { dateStyle: "medium", timeStyle: "short" })}.`);
      }
      return said.join(" ");
    },
  },
  {
    key: "home", icon: "mdi:home-heart", title: "Welcome home",
    text: "Turns House Sitter off when all of these people are home.",
    form: [["people", "People", ent("person", true)]],
  },
  {
    key: "arrival", icon: "mdi:car-arrow-right", title: "Arrival lights",
    text: "After dark, turns lights on when someone gets close to home. This works even when House Sitter is off.",
    form: [
      ["people", "People", ent("person", true)],
      ["lights", "Lights", ent(LS, true)],
      ["distance", "Distance from home", (hass) => ({ number: { min: 0.1, max: 50, step: 0.1, mode: "box", unit_of_measurement: hass.config.unit_system.length } })],
    ],
  },
];

const CSS = `
:host{display:block;min-height:100vh;background:var(--primary-background-color);color:var(--primary-text-color)}
.bar{position:sticky;top:0;z-index:4;display:flex;align-items:center;gap:8px;height:56px;padding:0 12px;background:var(--app-header-background-color,var(--primary-color));color:var(--app-header-text-color,#fff);font-size:20px}
.bar span{flex:1}
main{max-width:760px;margin:0 auto;padding:16px 16px 96px;display:grid;grid-template-columns:minmax(0,1fr);gap:16px}
section{background:var(--card-background-color);border:1px solid var(--divider-color);border-radius:12px;padding:16px}
.top{display:flex;align-items:center;gap:12px}
.top ha-icon{color:var(--primary-color)}
.top h2{flex:1;margin:0;font-size:18px;font-weight:500}
p{margin:6px 0 14px;color:var(--secondary-text-color);line-height:1.4}
.item{border:1px solid var(--divider-color);border-radius:8px;padding:12px;margin-bottom:12px}
button{font:inherit;cursor:pointer;border-radius:18px;padding:8px 16px;border:1px solid var(--divider-color);background:none;color:var(--primary-color)}
button.main{background:var(--primary-color);color:var(--text-primary-color,#fff);border-color:transparent}
button.red{color:var(--error-color);margin-top:10px}
button.try{margin:10px 8px 0 0}
.links{display:flex;flex-wrap:wrap;gap:10px 18px;margin-top:12px}
a{color:var(--primary-color)}
.said{color:var(--secondary-text-color);margin-right:8px}
button:disabled{opacity:.5;cursor:default}
.add{margin-bottom:14px}
.off{opacity:.55}
ul{list-style:none;margin:8px 0 0;padding:0;max-height:260px;overflow:auto}
li{display:flex;gap:12px;padding:5px 0}
li time{flex:0 0 118px;color:var(--secondary-text-color)}
h3{margin:14px 0 0;font-size:14px;font-weight:500}
.save{position:fixed;left:0;right:0;bottom:0;z-index:5;display:flex;justify-content:center;align-items:center;gap:12px;padding:12px;background:var(--card-background-color);border-top:1px solid var(--divider-color)}
.save[hidden]{display:none}
.err{color:var(--error-color)}
`;

// Home Assistant loads its form parts only when needed, so ask for them.
async function loadForm() {
  if (customElements.get("ha-form") && customElements.get("ha-selector")) return;
  if (!window.loadCardHelpers) {
    await customElements.whenDefined("partial-panel-resolver");
    const resolver = document.createElement("partial-panel-resolver");
    const routes = resolver._getRoutes ? resolver._getRoutes([{ component_name: "lovelace", url_path: "x" }]) : resolver.getRoutes([{ component_name: "lovelace", url_path: "x" }]);
    await routes?.routes?.x?.load?.();
  }
  const helpers = await window.loadCardHelpers();
  const card = await helpers.createCardElement({ type: "button" });
  await customElements.whenDefined(card.localName);
  await card.constructor.getConfigElement();
  await customElements.whenDefined("ha-form");
}

const el = (tag, props = {}, ...kids) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
};
const copy = (value) => JSON.parse(JSON.stringify(value));

class HouseSitterPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._forms = [];
  }

  set hass(hass) {
    this._hass = hass;
    for (const form of this._forms) form.hass = hass;
    if (this._menu) this._menu.hass = hass;
    this._start();
  }

  set narrow(value) {
    this._narrow = value;
    if (this._menu) this._menu.narrow = value;
  }

  connectedCallback() {
    this._start();
  }

  disconnectedCallback() {
    this._unsub?.then((stop) => stop()).catch(() => {});
    this._unsub = undefined;
  }

  _start() {
    if (this._unsub || !this._hass || !this.isConnected) return;
    this._unsub = this._hass.connection.subscribeMessage((data) => this._update(data), { type: "house_sitter/subscribe" });
    this._unsub.catch((err) => {
      this.shadowRoot.replaceChildren(el("style", { textContent: CSS }), el("main", {}, el("p", { className: "err", textContent: err.message || "House Sitter is not running." })));
    });
  }

  async _update(data) {
    this._data = data;
    if (!this._settings) {
      this._settings = copy(data.settings);
      await loadForm().catch((err) => console.error("House Sitter: form parts did not load", err));
      this._build();
    }
    this._status();
  }

  _build() {
    this._forms = [];
    this._notes = [];
    this._menu = Object.assign(document.createElement("ha-menu-button"), { hass: this._hass, narrow: this._narrow });
    this._power = this._toggle(false, (on) => this._setActive(on), "House Sitter");
    this._state = el("p");
    this._lists = el("div");
    const status = el("section", {}, this._top("mdi:palm-tree", "House Sitter", this._power), this._state, this._lists);

    this._error = el("span", { className: "err" });
    this._saveButton = el("button", { className: "main", textContent: "Save", onclick: () => this._save() });
    this._bar = el("div", { className: "save", hidden: true }, this._error,
      el("button", { textContent: "Undo changes", onclick: () => this._undo() }), this._saveButton);

    const services = Object.keys(this._hass.services.notify || {}).filter((name) => !["send_message", "persistent_notification"].includes(name)).sort();
    const notify = el("section", {}, this._top("mdi:bell", "Notifications"),
      el("p", { textContent: "Who hears about doors, cameras and the automatic start." }),
      services.length ? this._form([["notify", "Send to", { select: { multiple: true, mode: "list", options: services } }]], this._settings)
        : el("p", { textContent: "No phone found yet. Install the Home Assistant app on your phone and sign in, then reload this page." }));

    this.shadowRoot.replaceChildren(
      el("style", { textContent: CSS }),
      el("div", { className: "bar" }, this._menu, el("span", { textContent: "House Sitter" })),
      el("main", {}, status, ...SECTIONS.map((section) => this._section(section)), notify),
      this._bar,
    );
  }

  _top(icon, title, control) {
    const picture = document.createElement("ha-icon");
    picture.icon = icon;
    return el("div", { className: "top" }, picture, el("h2", { textContent: title }), ...(control ? [control] : []));
  }

  _toggle(checked, changed, label) {
    const toggle = document.createElement("ha-switch");
    toggle.checked = checked;
    toggle.setAttribute("aria-label", label);
    toggle.addEventListener("change", () => changed(toggle.checked));
    return toggle;
  }

  _section(section) {
    const conf = this._settings[section.store || section.key];
    const body = el("div", { className: conf.enabled || section.store ? "" : "off" });
    const toggle = section.store ? null : this._toggle(conf.enabled, (on) => {
      conf.enabled = on;
      body.className = on ? "" : "off";
      this._changed();
    }, section.title);
    if (section.top) body.append(this._form(section.top, conf));
    if (section.item) {
      const list = el("div");
      const draw = () => list.replaceChildren(...conf.items.map((item, index) => el("div", { className: "item" },
        this._form(section.item, item),
        ...(section.extra ? section.extra(this, item) : []),
        el("button", { className: "red", textContent: "Remove", onclick: () => { conf.items.splice(index, 1); draw(); this._changed(); } }))));
      draw();
      const all = el("div", {}, list, el("button", { className: "add", textContent: section.add, onclick: () => { conf.items.push(copy(section.fresh)); draw(); this._changed(); } }));
      const show = () => { all.hidden = !!section.noList?.(conf); };
      show();
      this._notes.push(show);
      body.append(all);
    }
    if (section.form) body.append(this._form(section.form, conf));
    if (section.note) {
      const note = el("p");
      const write = () => { note.textContent = section.note(this._hass, conf, this); };
      write();
      this._notes.push(write);
      body.append(note);
    }
    if (section.links) body.append(el("div", { className: "links" }, ...section.links.map(([text, href]) =>
      el("a", { textContent: text, href, target: href.startsWith("http") ? "_blank" : "_top", rel: "noopener" }))));
    return el("section", {}, this._top(section.icon, section.title, toggle), el("p", { textContent: section.text }), body);
  }

  _form(fields, target) {
    const form = document.createElement("ha-form");
    form.hass = this._hass;
    const schema = () => fields.filter((field) => !field[4] || field[4](target))
      .map(([name, , selector]) => ({ name, selector: typeof selector === "function" ? selector(this._hass, this) : selector }));
    form.schema = schema();
    form.computeLabel = (field) => fields.find(([name]) => name === field.name)[1];
    form.computeHelper = (field) => fields.find(([name]) => name === field.name)[3];
    form.data = Object.fromEntries(fields.map(([name]) => [name, target[name] ?? undefined]));
    form.addEventListener("value-changed", (event) => {
      event.stopPropagation();
      form.data = event.detail.value;
      for (const [name] of fields) target[name] = event.detail.value[name] ?? null;
      if (fields.some((field) => field[4])) form.schema = schema();
      this._changed();
    });
    this._forms.push(form);
    return form;
  }

  _changed() {
    this._bar.hidden = false;
    this._error.textContent = "";
    for (const write of this._notes) write();
  }

  _undo() {
    this._settings = copy(this._data.settings);
    this._build();
    this._status();
  }

  async _save() {
    const settings = copy(this._settings);
    for (const section of SECTIONS) {
      if (!section.item) continue;
      // A box that is not shown can't be filled in.
      if (section.noList?.(settings[section.key])) settings[section.key].items = settings[section.key].items.filter((item) => item[section.main]);
      if (settings[section.key].items.some((item) => !item[section.main])) {
        this._error.textContent = `${section.title}: fill in the ${section.key === "tv" ? "TV" : section.main} or remove the empty box.`;
        return;
      }
    }
    // An emptied box means "use the default".
    const clean = (value) => {
      if (Array.isArray(value)) return value.map(clean);
      if (!value || typeof value !== "object") return value;
      return Object.fromEntries(Object.entries(value).filter(([, v]) => v !== null && v !== "").map(([k, v]) => [k, clean(v)]));
    };
    this._saveButton.disabled = true;
    try {
      await this._hass.callWS({ type: "house_sitter/save", settings: clean(settings) });
      this._undo();
    } catch (err) {
      this._error.textContent = err.message || "Could not save.";
    } finally {
      this._saveButton.disabled = false;
    }
  }

  async _setActive(on) {
    const id = Object.values(this._hass.entities).find((entity) => entity.platform === "house_sitter")?.entity_id;
    try {
      await this._hass.callService("switch", on ? "turn_on" : "turn_off", { entity_id: id });
    } catch (err) {
      this._status();
    }
  }

  _status() {
    if (!this._power) return;
    const { active, since, plan, log } = this._data;
    const lang = this._hass.locale?.language;
    const at = (iso, style) => new Date(iso).toLocaleString(lang, style);
    this._power.checked = active;
    for (const write of this._notes) write();
    this._state.textContent = active ? `On since ${at(since, { dateStyle: "medium", timeStyle: "short" })}` : "Off. Turn it on when you leave.";
    const rows = (title, items, style) => items.length ? [el("h3", { textContent: title }), el("ul", {}, ...items.map((row) =>
      el("li", {}, el("time", { textContent: at(row.time, style) }), el("span", { textContent: row.text }))))] : [];
    this._lists.replaceChildren(
      ...rows(active ? "Today's plan" : "Today's plan, if it were on", plan, { timeStyle: "short" }),
      ...rows("Recent activity", log, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }));
  }
}

if (!customElements.get("house-sitter-panel")) customElements.define("house-sitter-panel", HouseSitterPanel);
