/**
 * The small part of the DOM that react-dom needs, so tests can mount real screens,
 * run their effects and click their controls under `node --test` without adding a
 * dependency. It does no layout or selectors; a real browser still has to be used
 * for those.
 *
 * Import this first: react-dom and TanStack Query look for `window` when they load.
 */
class Target {
  listeners = new Map();
  addEventListener(type, listener, options) {
    const capture = options === true || Boolean(options?.capture);
    const list = this.listeners.get(type) ?? [];
    list.push({ listener, capture });
    this.listeners.set(type, list);
  }
  removeEventListener(type, listener) {
    this.listeners.set(type, (this.listeners.get(type) ?? []).filter((entry) => entry.listener !== listener));
  }
}

class Node extends Target {
  childNodes = [];
  parentNode = null;
  constructor(nodeType, nodeName, ownerDocument) {
    super();
    Object.assign(this, { nodeType, nodeName, ownerDocument });
  }
  get firstChild() { return this.childNodes[0] ?? null; }
  get lastChild() { return this.childNodes.at(-1) ?? null; }
  get nextSibling() { return this.parentNode?.childNodes[this.parentNode.childNodes.indexOf(this) + 1] ?? null; }
  insertBefore(child, before) {
    child.parentNode?.removeChild(child);
    const at = before ? this.childNodes.indexOf(before) : this.childNodes.length;
    this.childNodes.splice(at, 0, child);
    child.parentNode = this;
    return child;
  }
  appendChild(child) { return this.insertBefore(child, null); }
  removeChild(child) {
    this.childNodes.splice(this.childNodes.indexOf(child), 1);
    child.parentNode = null;
    return child;
  }
  contains(other) { return other === this || this.childNodes.some((child) => child.contains(other)); }
  get textContent() { return this.childNodes.filter((child) => child.nodeType !== 8).map((child) => child.textContent).join(""); }
  set textContent(value) {
    this.childNodes = [];
    if (value !== "") this.appendChild(this.ownerDocument.createTextNode(String(value)));
  }
}

class CharacterData extends Node {
  constructor(nodeType, name, data, document) {
    super(nodeType, name, document);
    this.nodeValue = data;
  }
  get textContent() { return this.nodeValue; }
  set textContent(value) { this.nodeValue = String(value); }
}

class Element extends Node {
  attributes = new Map();
  style = { setProperty() {}, removeProperty() {} };
  #value = "";
  constructor(tag, namespaceURI, document) {
    super(1, namespaceURI.endsWith("xhtml") ? tag.toUpperCase() : tag, document);
    Object.assign(this, { tagName: this.nodeName, namespaceURI });
  }
  setAttribute(name, value) { this.attributes.set(name, String(value)); }
  setAttributeNS(_namespace, name, value) { this.setAttribute(name, value); }
  getAttribute(name) { return this.attributes.get(name) ?? null; }
  hasAttribute(name) { return this.attributes.has(name); }
  removeAttribute(name) { this.attributes.delete(name); }
  get type() { return this.getAttribute("type") ?? (this.tagName === "INPUT" ? "text" : ""); }
  set type(value) { this.setAttribute("type", value); }
  get value() { return this.#value; }
  set value(value) { this.#value = String(value); }
  focus() {}
  blur() {}
}

const HTML = "http://www.w3.org/1999/xhtml";

class Document extends Node {
  constructor() {
    super(9, "#document", null);
    this.documentElement = this.appendChild(this.createElement("html"));
    this.body = this.documentElement.appendChild(this.createElement("body"));
    this.activeElement = this.body;
    this.visibilityState = "visible";
    this.oninput = null; // react-dom asks whether "input" events exist
  }
  createElement(tag) { return new Element(tag, HTML, this); }
  createElementNS(namespace, tag) { return new Element(tag, namespace, this); }
  createTextNode(data) { return new CharacterData(3, "#text", data, this); }
  createComment(data) { return new CharacterData(8, "#comment", data, this); }
}

const document = new Document();
const window = Object.assign(new Target(), {
  document,
  navigator: { userAgent: "node" },
  location: new URL("http://localhost/"),
  HTMLIFrameElement: class {},
  innerWidth: 1280,
  matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
  confirm: () => false,
});
document.defaultView = window;
globalThis.window = window;
globalThis.document = document;

function fire(target, type, extra = {}) {
  let stopped = false;
  const event = {
    type, target, bubbles: true, cancelable: true, button: 0, timeStamp: Date.now(), defaultPrevented: false,
    preventDefault() { this.defaultPrevented = true; },
    stopPropagation() { stopped = true; },
    ...extra,
  };
  const path = [];
  for (let node = target; node; node = node.parentNode) path.push(node);
  const run = (node, capture) => {
    for (const entry of node.listeners.get(type) ?? []) {
      if (entry.capture === capture && !stopped) entry.listener.call(node, Object.assign(event, { currentTarget: node }));
    }
  };
  [...path].reverse().forEach((node) => run(node, true));
  path.forEach((node) => run(node, false));
}

const all = (node) => [node, ...node.childNodes.flatMap(all)];

const closest = (node, tag) => (!node || node.tagName === tag ? node : closest(node.parentNode, tag));

/** The text of the `<label>` around a form field. */
const labelText = (node) => (node.tagName === "INPUT" ? closest(node, "LABEL")?.textContent.trim() : undefined);

/** Resolves with the first truthy result of `check`; React and the query library work between tries. */
export async function until(check, label, timeoutMs = 3_000) {
  const deadline = Date.now() + timeoutMs;
  for (;;) {
    const result = check();
    if (result) return result;
    if (Date.now() > deadline) throw new Error(`Timed out waiting for ${label}`);
    await new Promise((resolve) => setImmediate(resolve));
  }
}

/** Mounts `element` for real (effects included) and returns ways to read and use it. */
export async function mount(element) {
  const { createRoot } = await import("react-dom/client");
  const container = document.body.appendChild(document.createElement("div"));
  const root = createRoot(container);
  root.render(element);
  const find = (tag, name) =>
    all(container).find((node) => node.tagName === tag.toUpperCase() && (node.textContent.trim() === name || node.getAttribute("aria-label") === name || labelText(node) === name));
  return {
    render: (next) => root.render(next),
    text: () => container.textContent,
    button: (name) => find("button", name),
    async click(name) {
      const button = await until(() => {
        const found = find("button", name);
        return found && !found.hasAttribute("disabled") ? found : null;
      }, `an enabled "${name}" button`);
      fire(button, "click");
    },
    async type(label, value) {
      const input = await until(() => find("input", label), `the "${label}" field`);
      // React remembers the last value it saw; writing past its tracker makes this count as typing.
      Object.getOwnPropertyDescriptor(Element.prototype, "value").set.call(input, value);
      fire(input, "input");
    },
    async tick(label) {
      const box = await until(() => find("input", label), `the "${label}" checkbox`);
      box.checked = !box.checked;
      fire(box, "click");
    },
    /** Submits the form around a button. The browser's own `required` check does not run here. */
    async submit(name) {
      fire(closest(await until(() => find("button", name), `the "${name}" button`), "FORM"), "submit");
    },
    unmount() {
      root.unmount();
      container.parentNode.removeChild(container);
    },
  };
}
