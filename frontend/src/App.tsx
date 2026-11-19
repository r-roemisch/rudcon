import { Route, Routes } from "react-router";

import { Shell } from "./components/Shell";
import { ArchivePage } from "./pages/Archive";
import { ChannelPage } from "./pages/ChannelPage";
import { CoreTextPage } from "./pages/CoreTextPage";
import { DocumentView } from "./pages/DocumentView";
import { IdeasPage } from "./pages/Ideas";
import { KnowledgeBasePage } from "./pages/KnowledgeBase";
import { ModelsPage } from "./pages/Models";
import { NoSuchScreen } from "./pages/NoSuchScreen";
import { SettingsPage } from "./pages/Settings";
import { StartPage } from "./pages/StartPage";
import { WorkshopPage } from "./pages/Workshop";
import { CHANNELS } from "./screens";

export function App() {
  return (
    <Routes>
      <Route element={<Shell />}>
        <Route index element={<StartPage />} />
        <Route path="ideas" element={<IdeasPage />} />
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
        <Route path="archive" element={<ArchivePage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="models" element={<ModelsPage />} />
        <Route path="*" element={<NoSuchScreen />} />
      </Route>
    </Routes>
  );
}
