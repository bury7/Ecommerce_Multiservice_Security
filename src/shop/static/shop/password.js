"use strict";

// Adds a show/hide button to every password field. Without JavaScript the field just stays hidden.
for (const input of document.querySelectorAll('input[type="password"]')) {
  const field = document.createElement("span");
  const button = document.createElement("button");

  const setVisible = (visible) => {
    input.type = visible ? "text" : "password";
    button.textContent = visible ? "Hide" : "Show";
    button.setAttribute("aria-label", visible ? "Hide password" : "Show password");
  };

  field.className = "password";
  button.type = "button";
  button.addEventListener("click", () => setVisible(input.type === "password"));
  // Hide it again before sending, so that the browser never remembers it as plain text.
  input.form?.addEventListener("submit", () => setVisible(false));

  input.replaceWith(field);
  field.append(input, button);
  setVisible(false);
}
