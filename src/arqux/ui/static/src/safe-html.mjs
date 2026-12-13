/* Single authorised HTML sink for the prototype.
 * All view builders return strings whose interpolations went through esc().
 * mount() is the ONLY place allowed to touch innerHTML; it accepts a plain
 * string or a SafeHtml wrapper produced by raw(). Every call site must only
 * ever feed it trusted, fully escaped template output — never user input.
 */
import { escapeText } from './security/sanitize.mjs';

class SafeHtml {
  constructor(value) { this.value = String(value); }
}

export function raw(value) {
  return new SafeHtml(value);
}

export function mount(element, value) {
  const markup = value instanceof SafeHtml ? value.value : escapeText(value);
  element.innerHTML = markup;
  return element;
}

export { escapeText as esc };
