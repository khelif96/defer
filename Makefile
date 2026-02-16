PROJECT_DIR := $(shell pwd)
CLI_DIR := $(PROJECT_DIR)/cli
APP_DIR := $(PROJECT_DIR)/app
INSTALL_BIN := /usr/local/bin/defer
APP_NAME := DeferMenuBar
APP_BUNDLE := $(HOME)/Applications/$(APP_NAME).app

.PHONY: all install cli-install app-build app-install agent-install uninstall clean test

all: app-build

# --- CLI ---
cli-install:
	chmod +x $(CLI_DIR)/defer
	chmod +x $(CLI_DIR)/defer_engine.py
	@if [ -w /usr/local/bin ]; then \
		ln -sf $(CLI_DIR)/defer $(INSTALL_BIN); \
	else \
		sudo ln -sf $(CLI_DIR)/defer $(INSTALL_BIN); \
	fi
	@echo "CLI installed: $(INSTALL_BIN) -> $(CLI_DIR)/defer"

# --- Swift App ---
app-build:
	cd $(APP_DIR) && swift build -c release

app-install: app-build
	@mkdir -p "$(APP_BUNDLE)/Contents/MacOS"
	@mkdir -p "$(APP_BUNDLE)/Contents/Resources"
	cp $(APP_DIR)/.build/release/$(APP_NAME) "$(APP_BUNDLE)/Contents/MacOS/$(APP_NAME)"
	@/usr/bin/python3 -c "\
import plistlib, pathlib;\
plist = {\
'CFBundleName': '$(APP_NAME)',\
'CFBundleIdentifier': 'com.defer.menubar',\
'CFBundleVersion': '1.0',\
'CFBundleShortVersionString': '1.0',\
'CFBundleExecutable': '$(APP_NAME)',\
'CFBundlePackageType': 'APPL',\
'LSUIElement': True,\
'LSMinimumSystemVersion': '14.0',\
'NSHumanReadableCopyright': 'Defer',\
};\
pathlib.Path('$(APP_BUNDLE)/Contents/Info.plist').write_bytes(plistlib.dumps(plist))"
	@echo "App installed: $(APP_BUNDLE)"

# --- LaunchAgent ---
agent-install: cli-install
	$(CLI_DIR)/defer install
	@echo "Agent installed and loaded."

# --- Full Install ---
install: cli-install app-install agent-install
	@echo ""
	@echo "=== Defer installed ==="
	@echo "CLI:   $(INSTALL_BIN)"
	@echo "App:   $(APP_BUNDLE)"
	@echo "Agent: ~/Library/LaunchAgents/com.defer.engine.plist"
	@echo "DB:    ~/.defer/queue.db"
	@echo ""
	@echo "To start the menu bar app:"
	@echo "  open '$(APP_BUNDLE)'"
	@echo ""
	@echo "To add to Login Items (auto-start):"
	@echo "  System Settings > General > Login Items > add DeferMenuBar"

# --- Uninstall ---
uninstall:
	$(CLI_DIR)/defer uninstall 2>/dev/null || true
	rm -f $(INSTALL_BIN)
	rm -rf "$(APP_BUNDLE)"
	@echo "Defer uninstalled. Database at ~/.defer/ preserved."

# --- Tests ---
test:
	cd $(CLI_DIR) && /usr/bin/python3 -m pytest tests/ -v

# --- Clean ---
clean:
	cd $(APP_DIR) && swift package clean 2>/dev/null || true
	@echo "Build artifacts cleaned."
