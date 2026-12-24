import React, { useEffect, useRef, useState } from 'react';
import { Bell, CheckCheck, AlertTriangle, Info, ShieldAlert } from 'lucide-react';
import { api } from '../../services/api';
import type { AppNotification } from '../../types';

interface NotificationBellProps {
  scope: 'owner' | 'admin';
  onNavigate?: (actionUrl?: string) => void;
}

export const NotificationBell: React.FC<NotificationBellProps> = ({ scope, onNavigate }) => {
  const [open, setOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [notifications, setNotifications] = useState<AppNotification[]>([]);
  const [loading, setLoading] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  const loadNotifications = async (silent = true) => {
    if (!silent) setLoading(true);
    try {
      const data = await api.getNotifications(scope);
      setUnreadCount(data.unread_count || 0);
      setNotifications(data.results || []);
    } catch {
      // keep existing state on transient error
    } finally {
      if (!silent) setLoading(false);
    }
  };

  useEffect(() => {
    loadNotifications(true);
    const interval = window.setInterval(() => loadNotifications(true), 60000);
    return () => window.clearInterval(interval);
  }, [scope]);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    if (open) {
      document.addEventListener('mousedown', handleClickOutside);
    }
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [open]);

  const handleToggle = () => {
    const next = !open;
    setOpen(next);
    if (next) loadNotifications(false);
  };

  const handleMarkRead = async (notif: AppNotification) => {
    if (!notif.is_read) {
      try {
        await api.markNotificationRead(notif.id);
        setNotifications((prev) => prev.map((n) => (n.id === notif.id ? { ...n, is_read: true } : n)));
        setUnreadCount((prev) => Math.max(0, prev - 1));
      } catch {
        // ignore
      }
    }
    if (onNavigate && notif.action_url) {
      setOpen(false);
      onNavigate(notif.action_url);
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await api.markAllNotificationsRead(scope);
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadCount(0);
    } catch {
      // ignore
    }
  };

  const renderSeverityIcon = (severity: AppNotification['severity']) => {
    if (severity === 'critical') return <ShieldAlert className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />;
    if (severity === 'warning') return <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />;
    return <Info className="w-4 h-4 text-amber-warm shrink-0 mt-0.5" />;
  };

  return (
    <div className="relative" ref={containerRef}>
      <button
        type="button"
        onClick={handleToggle}
        aria-label="Notifications"
        className="relative inline-flex items-center justify-center p-2.5 rounded-xl bg-white border border-latte text-espresso hover:bg-cream transition-colors shadow-sm"
      >
        <Bell className="w-5 h-5" />
        {unreadCount > 0 && (
          <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-rose-600 text-white text-[10px] font-bold flex items-center justify-center">
            {unreadCount > 99 ? '99+' : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 mt-2 w-80 sm:w-96 bg-white rounded-2xl border border-latte shadow-xl z-50 overflow-hidden">
          <div className="px-4 py-3 border-b border-latte/60 flex items-center justify-between bg-cream/40">
            <div>
              <h3 className="text-sm font-bold text-espresso">Notifications</h3>
              <p className="text-[11px] text-coffee-brown">
                {unreadCount > 0 ? `${unreadCount} unread` : 'All caught up'}
              </p>
            </div>
            {unreadCount > 0 && (
              <button
                type="button"
                onClick={handleMarkAllRead}
                className="inline-flex items-center gap-1 text-xs font-semibold text-amber-warm hover:text-espresso"
              >
                <CheckCheck className="w-3.5 h-3.5" />
                Mark all read
              </button>
            )}
          </div>

          <div className="max-h-96 overflow-y-auto divide-y divide-latte/40">
            {loading && notifications.length === 0 ? (
              <div className="p-6 text-center text-xs text-coffee-brown">Loading notifications...</div>
            ) : notifications.length === 0 ? (
              <div className="p-6 text-center text-xs text-coffee-brown">
                No notifications yet.
              </div>
            ) : (
              notifications.map((notif) => (
                <button
                  key={notif.id}
                  type="button"
                  onClick={() => handleMarkRead(notif)}
                  className={`w-full text-left px-4 py-3 flex items-start gap-3 transition-colors hover:bg-cream/50 ${
                    !notif.is_read ? 'bg-amber-50/40' : 'bg-white'
                  }`}
                >
                  {renderSeverityIcon(notif.severity)}
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold text-espresso truncate">{notif.title}</span>
                      {!notif.is_read && <span className="w-2 h-2 rounded-full bg-amber-warm shrink-0" />}
                    </div>
                    <p className="text-xs text-coffee-brown mt-0.5 line-clamp-3">{notif.message}</p>
                    <div className="flex items-center gap-2 mt-1.5 text-[10px] text-coffee-brown/70">
                      {notif.cafe_code && (
                        <span className="px-1.5 py-0.5 rounded bg-latte/40 font-mono text-espresso">
                          {notif.cafe_code}
                        </span>
                      )}
                      <span>{new Date(notif.created_at).toLocaleString()}</span>
                    </div>
                  </div>
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
};
