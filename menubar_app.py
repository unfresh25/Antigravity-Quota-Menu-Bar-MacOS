"""
Antigravity Quota Menu Bar App

A macOS menu bar application that displays Antigravity quota information in real-time.
"""

import rumps
import threading
import time
import os
import sys
from datetime import datetime, timezone
from check_quota import get_quota_data, format_number


def get_resource_path(relative_path):
    """Get absolute path to resource, works for dev and for PyInstaller/py2app"""
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.environ.get('RESOURCEPATH')
        if not base_path:
             base_path = os.path.dirname(os.path.abspath(__file__))

    return os.path.join(base_path, relative_path)


ICON_PATH = get_resource_path("icon.png")


class AntigravityQuotaApp(rumps.App):
    def __init__(self):
        super(AntigravityQuotaApp, self).__init__(
            "Antigravity Quota",
            icon=None,
            quit_button=None
        )
        
        self.refresh_interval = 300
        self.notification_threshold = 20
        self.last_notification_time = 0
        
        self.menu = [
            rumps.MenuItem("Loading...", callback=None),
            None,
            rumps.MenuItem("Refresh Now", callback=self.refresh_now),
            None,
            rumps.MenuItem("Quit", callback=self.quit_app)
        ]
        
        self.update_quota()
        self.start_refresh_timer()
    
    def start_refresh_timer(self):
        """Start background timer to refresh quota data."""
        def refresh_loop():
            while True:
                time.sleep(self.refresh_interval)
                self.update_quota()
        
        refresh_thread = threading.Thread(target=refresh_loop, daemon=True)
        refresh_thread.start()
    
    def update_quota(self):
        """Fetch and update quota data."""
        try:
            result = get_quota_data()
            
            if not result['success']:
                self.title = "⚠️ Error"
                self.menu.clear()
                self.menu = [
                    rumps.MenuItem(f"Error: {result['error']}", callback=None),
                    None,
                    rumps.MenuItem("Refresh Now", callback=self.refresh_now),
                    None,
                    rumps.MenuItem("Quit", callback=self.quit_app)
                ]
                return
            
            self.title = None
            self.icon = ICON_PATH

            prompt_pct = (result['prompt_available'] / result['prompt_total'] * 100) if result['prompt_total'] > 0 else 0
            
            current_time = time.time()
            if prompt_pct < self.notification_threshold and (current_time - self.last_notification_time) > 3600:
                try:
                    rumps.notification(
                        title="Antigravity Quota Low",
                        subtitle=f"Prompt credits at {prompt_pct:.1f}%",
                        message=f"{format_number(result['prompt_available'])} / {format_number(result['prompt_total'])} remaining"
                    )
                    self.last_notification_time = current_time
                except RuntimeError:
                    pass
            
            menu_items = []
            
            menu_items.append(rumps.MenuItem(f"{result['plan_name']} Plan", callback=None))
            menu_items.append(None)
            
            menu_items.append(rumps.MenuItem("Model Quotas:", callback=None))
            
            for model in result['models']:
                pct = model['remaining_pct']
                status = "✓" if pct > 50 else ("⚠️" if pct > 20 else "❌")
                reset_info = model.get('reset_desc', 'Unknown')
                menu_items.append(rumps.MenuItem(
                    f"  {status} {model['label']}: {pct:.0f}% - {reset_info}",
                    callback=None
                ))
            
            menu_items.append(None)
            
            now = datetime.now().strftime("%H:%M:%S")
            menu_items.append(rumps.MenuItem(f"Updated: {now}", callback=None))
            
            menu_items.append(None)
            
            menu_items.append(rumps.MenuItem("Refresh Now", callback=self.refresh_now))
            menu_items.append(None)
            menu_items.append(rumps.MenuItem("Quit", callback=self.quit_app))
            
            self.menu.clear()
            for item in menu_items:
                if item is None:
                    self.menu.add(rumps.separator)
                else:
                    self.menu.add(item)
                    
        except Exception as e:
            print(f"Error updating quota: {e}")
            self.title = "⚠️"
            self.menu.clear()
            self.menu = [
                rumps.MenuItem("Internal Error", callback=None),
                rumps.MenuItem(str(e)[:50], callback=None),
                None,
                rumps.MenuItem("Refresh Now", callback=self.refresh_now),
                None,
                rumps.MenuItem("Quit", callback=self.quit_app)
            ]
    
    @rumps.clicked("Refresh Now")
    def refresh_now(self, _):
        """Manual refresh callback."""
        self.update_quota()
    
    @rumps.clicked("Quit")
    def quit_app(self, _):
        """Quit the application."""
        rumps.quit_application()


if __name__ == "__main__":
    app = AntigravityQuotaApp()
    app.run()
