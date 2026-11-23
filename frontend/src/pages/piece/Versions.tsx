import { type Piece, versionLabel } from "../../pieces";

// Earlier and Later under the Preview: every version of the draft is kept, and the one
// shown is brought back with the Author's edits to it.
export function Versions({
  versions,
  disabled,
  onShow,
}: {
  versions: Piece["versions"];
  disabled: boolean;
  onShow: (number: number) => void;
}) {
  const at = versions.list.findIndex((version) => version.number === versions.shown);
  if (versions.list.length < 2 || at < 0) {
    return null;
  }
  const earlier = versions.list[at - 1];
  const later = versions.list[at + 1];
  return (
    <div className="pp-versions" role="group" aria-label="Versions of the draft">
      <button type="button" className="pp-quiet-button" disabled={disabled || !earlier} onClick={() => earlier && onShow(earlier.number)}>
        Earlier
      </button>
      <span className="pp-version-now">
        Version {at + 1} of {versions.list.length}
      </span>
      <button type="button" className="pp-quiet-button" disabled={disabled || !later} onClick={() => later && onShow(later.number)}>
        Later
      </button>
      <span className="pp-version-what">{versionLabel(versions.list[at]!)}</span>
    </div>
  );
}
