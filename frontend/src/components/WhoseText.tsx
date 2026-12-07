import type { Origin } from "../knowledge";

// Whose text a document is. Only the Author's own text ever serves as an example of how
// they write, so this is asked every time something is added.
export function WhoseText({
  name,
  value,
  onChange,
}: {
  name: string;
  value: Origin;
  onChange: (origin: Origin) => void;
}) {
  return (
    <fieldset className="choice">
      <legend>Whose text is it?</legend>
      <label>
        <input
          type="radio"
          name={name}
          checked={value === "someone_else"}
          onChange={() => onChange("someone_else")}
        />
        Someone else's
      </label>
      <label>
        <input type="radio" name={name} checked={value === "mine"} onChange={() => onChange("mine")} />
        Mine
      </label>
    </fieldset>
  );
}
