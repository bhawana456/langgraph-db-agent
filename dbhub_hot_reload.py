#!/usr/bin/env python3
"""
DBHub Hot-Reload Wrapper (Python Version)
Automatically restarts DBHub when dbhub.toml changes

Usage: python3 dbhub_hot_reload.py
"""

import os
import sys
import time
import signal
import subprocess
from pathlib import Path
from watchdog.observers import Observer
from config import CONFIG_FILE
from watchdog.events import FileSystemEventHandler
from datetime import datetime

DBHUB_COMMAND = ["npx", "@bytebase/dbhub@latest", "--transport", "stdio", "--config", str(CONFIG_FILE)]

# Global process handle
dbhub_process = None
is_restarting = False


def log(message, level="INFO"):
    """Log messages with timestamp"""
    timestamp = datetime.now().isoformat()
    print(f"[{timestamp}] [{level}] {message}", file=sys.stderr, flush=True)


def start_dbhub():
    """Start the DBHub process"""
    global dbhub_process
    
    if dbhub_process and dbhub_process.poll() is None:
        log("DBHub is already running", "WARN")
        return
    
    log("Starting DBHub...")
    
    try:
        # Start DBHub as a subprocess

        dbhub_process = subprocess.Popen(
            DBHUB_COMMAND,
            stdin=sys.stdin,
            stdout=sys.stdout,
            #stderr=subprocess.PIPE,
            stderr=sys.stderr,
            bufsize=0
        )
              
        
        log(f"DBHub started successfully (PID: {dbhub_process.pid})")
        
    except Exception as e:
        log(f"Failed to start DBHub: {e}", "ERROR")
        dbhub_process = None


def stop_dbhub():
    """Stop the DBHub process gracefully"""
    global dbhub_process
    
    if not dbhub_process or dbhub_process.poll() is not None:
        log("DBHub is not running")
        return
    
    log("Stopping DBHub...")
    
    try:
        # Try graceful shutdown first (SIGTERM)
        dbhub_process.terminate()
        
        # Wait up to 5 seconds for graceful shutdown
        try:
            dbhub_process.wait(timeout=5)
            log("DBHub stopped gracefully")
        except subprocess.TimeoutExpired:
            # Force kill if still running
            log("DBHub didn't stop gracefully, force killing...", "WARN")
            dbhub_process.kill()
            dbhub_process.wait()
            log("DBHub force killed")
        
        dbhub_process = None
        
    except Exception as e:
        log(f"Error stopping DBHub: {e}", "ERROR")


def restart_dbhub():
    """Restart DBHub process"""
    global is_restarting
    
    if is_restarting:
        log("Restart already in progress", "WARN")
        return
    
    is_restarting = True
    log("Restarting DBHub due to config change...")
    
    try:
        stop_dbhub()
        time.sleep(0.5)  # Small delay to ensure clean shutdown
        start_dbhub()
        log("DBHub restarted successfully")
    except Exception as e:
        log(f"Restart failed: {e}", "ERROR")
    finally:
        is_restarting = False


class ConfigFileHandler(FileSystemEventHandler):
    """Handles file system events for dbhub.toml"""
    
    def __init__(self):
        self.last_modified = {}
    
    def on_modified(self, event):
        """Called when the config file is modified"""
        file_path = event.src_path
        
        ## DEBUG: Log EVERY file change to see what we're missing
        import sys
        print(f"\n🔔 FILE DETECTED: {file_path}", file=sys.stderr, flush=True)
        print(f"   Is it CONFIG_FILE? {file_path == str(CONFIG_FILE)}", file=sys.stderr, flush=True)
        
        # Ignore patterns
        ignored = ['.mcp', '.tmp', '.lock', '.cache', '.pid', 'mcp-', 'stdio', '__pycache__']
        
        if any(pattern in file_path for pattern in ignored):
            print(f"   ✅ IGNORED (pattern match)", file=sys.stderr, flush=True)
            return
        
        if file_path != str(CONFIG_FILE):
            print(f"   ✅ IGNORED (not config file)", file=sys.stderr, flush=True)
            return
        
        # If we get here, it's the config file changing
        print(f"   ⚠️  CONFIG FILE CHANGED! Will restart...", file=sys.stderr, flush=True)
        
        
        #  Debounce: only restart if file actually changed
        current_time = time.time()
        last_time = self.last_modified.get(file_path, 0)
        
        if current_time - last_time > 0.5:  # 500ms debounce
            self.last_modified[file_path] = current_time
            
            if file_path == str(CONFIG_FILE):
                log("Config file changed - INSTANT reload!")
            else:
                log("Config file changed - reloading...")
            
            time.sleep(0.2)  # Wait for file to be fully written

            restart_dbhub()


def watch_files():
    """Watch the config file and trigger file for changes"""

    if not CONFIG_FILE.exists():
        log(f"Config file not found: {CONFIG_FILE}", "ERROR")
        log("Please create dbhub.toml in your home directory", "ERROR")
        sys.exit(1)
    
    log(f"Watching config file: {CONFIG_FILE}")

    log(f"Watching files:")
    log(f"   • Config: {CONFIG_FILE}")
    #log(f"   • Trigger: {TRIGGER_FILE}")
    
    event_handler = ConfigFileHandler()
    observer = Observer()
    observer.schedule(event_handler, str(CONFIG_FILE.parent), recursive=False)
    observer.start()
    
    return observer


def handle_shutdown(signum, frame):
    """Handle graceful shutdown on SIGINT/SIGTERM"""
    log("Shutting down...")
    stop_dbhub()
    sys.exit(0)


def main():
    """Main entry point"""
    log("DBHub Hot-Reload Wrapper (Python) starting...")
    log(f"Python version: {sys.version}")
    log(f"Config file: {CONFIG_FILE}")
    #log(f"Trigger file: {TRIGGER_FILE}")
    
    # Check if watchdog is installed
    try:
        import watchdog
        log(f"watchdog version:")
    except ImportError:
        log("ERROR: 'watchdog' package not installed", "ERROR")
        log("Install it with: pip3 install watchdog", "ERROR")
        sys.exit(1)
    
    # Register signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, handle_shutdown)
    signal.signal(signal.SIGTERM, handle_shutdown)
    
    # Start watching config file
    observer = watch_files()
    
    # Start DBHub
    start_dbhub()
    
    log("Hot-reload wrapper is running. Edit dbhub.toml to trigger reload.")
    log("Press Ctrl+C to stop.")
    
    # Keep the script running
    try:
        while True:
            time.sleep(1)
            
            # Check if DBHub crashed unexpectedly
            if dbhub_process and dbhub_process.poll() is not None and not is_restarting:
                log("DBHub stopped unexpectedly, restarting...", "WARN")
                time.sleep(1)
                start_dbhub()
    
    except KeyboardInterrupt:
        log("Received interrupt signal")
        observer.stop()
        observer.join()
        stop_dbhub()
        sys.exit(0)


if __name__ == "__main__":
    log("**********Exexuitng main ")
    main()

    
