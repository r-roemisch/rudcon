import { PartCounter } from "../../components/Preview";
import type { Part } from "../../pieces";

// Three new versions of one part: one replaces the Author's when chosen, or none does.
export function RewriteChoices({
  part,
  options,
  words,
  measure = (option) => option,
  onPick,
  onKeep,
}: {
  part: Part;
  options: string[];
  // For selected words: the words the versions replace.
  words?: string;
  // The part as it would be with a version in place, for its counter.
  measure?: (option: string) => string;
  onPick: (text: string) => void;
  onKeep: () => void;
}) {
  const label = words ? "New versions of the selected words" : `New versions of the ${part.name.toLowerCase()}`;
  return (
    <div className="rewrite-choices" role="group" aria-label={label}>
      <p className="hint">
        {words ? (
          <>
            For <q>{words.length > 80 ? `${words.slice(0, 80).trimEnd()}…` : words}</q>: pick one to put in their place,
            or keep yours.
          </>
        ) : (
          "Pick one to replace yours, or keep yours. You can still edit it afterwards."
        )}
      </p>
      <ol>
        {options.map((option, index) => (
          <li key={index} className="rewrite-option">
            <p>{option}</p>
            <div className="rewrite-option-foot">
              <PartCounter part={part} value={measure(option)} id={`option-${part.key}-${index}`} />
              <button type="button" className="button button-small" onClick={() => onPick(option)}>
                Use this
              </button>
            </div>
          </li>
        ))}
      </ol>
      <button type="button" className="button button-small button-quiet" onClick={onKeep}>
        Keep mine
      </button>
    </div>
  );
}
