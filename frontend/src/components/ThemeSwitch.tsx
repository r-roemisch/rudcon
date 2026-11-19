import { useState } from "react";

// Light, dark, or whatever the system uses. The choice is kept in this browser only, and
// public/theme.js applies it before the first paint.

type Theme = "system" | "light" | "dark";

const KEY = "rudcon-theme";
const OPTIONS: { value: Theme; label: string }[] = [
  { value: "system", label: "System" },
  { value: "light", label: "Light" },
  { value: "dark", label: "Dark" },
];

function storedTheme(): Theme {
  try {
    const value = localStorage.getItem(KEY);
    return value === "light" || value === "dark" ? value : "system";
  } catch {
    return "system";
  }
}

export function ThemeSwitch() {
  const [theme, setTheme] = useState<Theme>(storedTheme);

  const choose = (next: Theme) => {
    setTheme(next);
    const root = document.documentElement;
    if (next === "system") {
      delete root.dataset.theme;
    } else {
      root.dataset.theme = next;
    }
    try {
      if (next === "system") {
        localStorage.removeItem(KEY);
      } else {
        localStorage.setItem(KEY, next);
      }
    } catch {
      // Storage is blocked: the choice lasts until the page is reloaded.
    }
  };

  return (
    <fieldset className="theme-switch">
      <legend className="visually-hidden">Colours</legend>
      {OPTIONS.map((option) => (
        <label key={option.value}>
          <input
            type="radio"
            name="theme"
            value={option.value}
            checked={theme === option.value}
            onChange={() => choose(option.value)}
          />
          <span>{option.label}</span>
        </label>
      ))}
    </fieldset>
  );
}
