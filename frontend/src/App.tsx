import { Route, Routes } from "react-router";

import { Shell } from "./components/Shell";
import { NoSuchScreen } from "./pages/NoSuchScreen";
import { NotBuilt } from "./pages/NotBuilt";
import { ALL_SCREENS } from "./screens";

export function App() {
  return (
    <Routes>
      <Route element={<Shell />}>
        {ALL_SCREENS.map((screen) =>
          screen.path === "/" ? (
            <Route key="start" index element={<NotBuilt screen={screen} />} />
          ) : (
            <Route
              key={screen.path}
              path={screen.path.slice(1)}
              element={<NotBuilt screen={screen} />}
            />
          ),
        )}
        <Route path="*" element={<NoSuchScreen />} />
      </Route>
    </Routes>
  );
}
