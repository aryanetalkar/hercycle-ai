import { useCallback, useEffect, useState } from "react";
import { Bell, Check } from "lucide-react";
import { dismissReminderRequest, getNotificationsRequest } from "../../api/phase11";

export default function NotificationBell() {
  const [items, setItems] = useState([]);
  const [open, setOpen] = useState(false);

  const loadNotifications = useCallback(async () => {
    try {
      const data = await getNotificationsRequest();
      setItems(data.items || []);
    } catch {
      // Ignore background poll errors silently in header
    }
  }, []);

  useEffect(() => {
    loadNotifications();
  }, [loadNotifications]);

  async function handleDismiss(reminderId) {
    if (!reminderId) return;
    try {
      await dismissReminderRequest(reminderId);
      await loadNotifications();
    } catch {
      // Ignore
    }
  }

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => {
          setOpen((prev) => !prev);
          if (!open) loadNotifications();
        }}
        aria-label={`Notifications (${items.length} due)`}
        aria-expanded={open}
        className="relative rounded-xl p-2 text-ink hover:bg-lavender-light cursor-pointer"
      >
        <Bell className="h-5 w-5" aria-hidden="true" />
        {items.length > 0 && (
          <span className="absolute right-1 top-1 flex h-4 w-4 items-center justify-center rounded-full bg-primary text-[10px] font-bold text-white">
            {items.length}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 z-50 mt-2 w-72 rounded-2xl border border-lavender-light bg-surface p-3 shadow-lg">
          <p className="text-xs font-semibold uppercase tracking-wider text-muted">
            In-App Notifications
          </p>
          {items.length === 0 ? (
            <p className="py-4 text-center text-xs text-muted">
              No due reminders right now.
            </p>
          ) : (
            <ul className="mt-2 space-y-2 max-h-64 overflow-y-auto">
              {items.map((item) => (
                <li
                  key={item.id}
                  className="flex items-start justify-between gap-2 rounded-xl bg-cream p-2.5 text-xs"
                >
                  <div>
                    <p className="font-medium text-ink">{item.title}</p>
                    <p className="text-[11px] text-muted">{item.due_at}</p>
                  </div>
                  {item.reminder_id && (
                    <button
                      type="button"
                      onClick={() => handleDismiss(item.reminder_id)}
                      aria-label="Dismiss reminder"
                      className="rounded p-1 text-primary hover:bg-lavender-light cursor-pointer"
                    >
                      <Check className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
