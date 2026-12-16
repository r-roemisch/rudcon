import { lazy, Suspense } from "react";
import { Route, Routes } from "react-router";

import { Shell } from "./components/Shell";
import { ArchivePage } from "./pages/Archive";
import { ChannelPage } from "./pages/ChannelPage";
import { CoreTextPage } from "./pages/CoreTextPage";
import { DecidingPage } from "./pages/Deciding";
import { DocumentView } from "./pages/DocumentView";
import { IdeasPage } from "./pages/Ideas";
import { InspirationPage } from "./pages/Inspiration";
import { KnowledgeBasePage } from "./pages/KnowledgeBase";
import { ModelsPage } from "./pages/Models";
import { NoSuchScreen } from "./pages/NoSuchScreen";
import { SettingsPage } from "./pages/Settings";
import { StartPage } from "./pages/StartPage";
import { WorkshopPage } from "./pages/Workshop";
import { CHANNELS } from "./screens";
import { Loading } from "./components/Loading";

// A Piece's own page is loaded when it is first opened, which keeps the first load small.
const PiecePage = lazy(() => import("./pages/PiecePage").then((module) => ({ default: module.PiecePage })));

export function App() {
  return (
    <Routes>
      <Route element={<Shell />}>
        <Route index element={<StartPage />} />
        <Route path="inspiration" element={<InspirationPage />} />
        <Route path="ideas" element={<IdeasPage />} />
        <Route path="deciding" element={<DecidingPage />} />
        <Route path="deciding/:ideaId" element={<DecidingPage />} />
        <Route path="workshop" element={<WorkshopPage />} />
        <Route path="workshop/:ideaId" element={<CoreTextPage />} />
        <Route path="knowledge" element={<KnowledgeBasePage />} />
        <Route path="knowledge/:subjectId" element={<KnowledgeBasePage />} />
        <Route path="knowledge/documents/:documentId" element={<DocumentView />} />
        {CHANNELS.map((channel) => (
          <Route
            key={channel.path}
            path={channel.path.slice(1)}
            element={<ChannelPage key={channel.path} screen={channel} />}
          />
        ))}
        {CHANNELS.map((channel) => (
          <Route
            key={`${channel.path}/pieces`}
            path={`${channel.path.slice(1)}/pieces/:pieceId`}
            element={
              <Suspense fallback={<Loading />}>
                <PiecePage key={channel.path} screen={channel} />
              </Suspense>
            }
          />
        ))}
        <Route path="archive" element={<ArchivePage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="models" element={<ModelsPage />} />
        <Route path="*" element={<NoSuchScreen />} />
      </Route>
    </Routes>
  );
}
