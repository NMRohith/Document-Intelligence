import { FileText, Files, House, LogOut, MessageSquareText, Upload, Users } from "lucide-react";
import { Link, NavLink } from "react-router";
import { signOut } from "../firebase";

const links = [
  { to: "/", label: "Home", icon: House },
  { to: "/chat", label: "Chat", icon: MessageSquareText },
  { to: "/documents", label: "Documents", icon: Files },
  { to: "/upload", label: "Upload", icon: Upload },
];

/** The menu: on the left on computers, along the top on phones. */
export default function Sidebar({ userName, isOwner }: { userName: string; isOwner: boolean }) {
  const shownLinks = isOwner ? [...links, { to: "/people", label: "People", icon: Users }] : links;

  return (
    <aside className="flex flex-wrap items-center gap-x-2 gap-y-1 bg-brand-950 p-3 text-white lg:sticky lg:top-0 lg:h-screen lg:w-64 lg:shrink-0 lg:flex-col lg:flex-nowrap lg:items-stretch lg:p-4">
      <p className="flex items-center gap-2 px-2 font-semibold tracking-tight whitespace-nowrap lg:mb-8 lg:pt-2">
        <span className="rounded-lg bg-brand-500 p-1.5">
          <FileText className="h-4 w-4" aria-hidden="true" />
        </span>
        Document Intelligence
      </p>

      <nav className="order-last flex w-full gap-1 lg:order-none lg:flex-1 lg:flex-col">
        {shownLinks.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end
            className={({ isActive }) =>
              `flex flex-1 flex-col items-center gap-1 rounded-xl px-1 py-2 text-xs font-medium transition lg:flex-none lg:flex-row lg:gap-3 lg:px-3 lg:py-2.5 lg:text-sm ${
                isActive ? "bg-white/15 text-white" : "text-brand-200 hover:bg-white/10 hover:text-white"
              }`
            }
          >
            <Icon className="h-5 w-5" aria-hidden="true" />
            {label}
          </NavLink>
        ))}
      </nav>

      <div className="ml-auto flex min-w-0 items-center gap-3 lg:ml-0 lg:border-t lg:border-white/10 lg:pt-4">
        <Link
          to="/profile"
          aria-label="Your profile"
          title="Your profile"
          className="flex min-w-0 flex-1 items-center gap-3 rounded-lg text-sm text-brand-100 hover:text-white"
        >
          <span
            aria-hidden="true"
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-brand-500 font-semibold text-white uppercase"
          >
            {userName[0]}
          </span>
          <span className="hidden truncate sm:block">{userName}</span>
        </Link>
        <button
          type="button"
          onClick={signOut}
          aria-label="Sign out"
          title="Sign out"
          className="rounded-lg p-2 text-brand-200 hover:bg-white/10 hover:text-white"
        >
          <LogOut className="h-5 w-5" aria-hidden="true" />
        </button>
      </div>
    </aside>
  );
}
