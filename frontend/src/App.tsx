import { NavLink, Route, Routes } from "react-router-dom";
import { FileListPage } from "@/pages/FileListPage";
import { ProgressPage } from "@/pages/ProgressPage";
import { PreviewPage } from "@/pages/PreviewPage";
import { ExportPage } from "@/pages/ExportPage";
import { cn } from "@/lib/utils";

export default function App() {
  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center justify-between border-b border-border bg-background px-6 py-3">
        <div className="flex items-center gap-6">
          <h1 className="text-lg font-semibold">PDF 智能解析工具</h1>
          <nav className="flex gap-1 text-sm">
            <NavItem to="/" label="文件" />
          </nav>
        </div>
        <span className="text-xs text-muted-foreground">MVP · v0.1</span>
      </header>
      <main className="flex-1 overflow-auto">
        <Routes>
          <Route path="/" element={<FileListPage />} />
          <Route path="/tasks/:id" element={<ProgressPage />} />
          <Route path="/tasks/:id/preview" element={<PreviewPage />} />
          <Route path="/tasks/:id/export" element={<ExportPage />} />
        </Routes>
      </main>
    </div>
  );
}

function NavItem({ to, label }: { to: string; label: string }) {
  return (
    <NavLink
      to={to}
      className={({ isActive }) =>
        cn(
          "rounded-md px-3 py-1.5",
          isActive ? "bg-accent text-accent-foreground" : "hover:bg-accent"
        )
      }
    >
      {label}
    </NavLink>
  );
}
