# AccessibleTerminalViewer Bridge

This local companion extension lets the AccessibleTerminalViewer NVDA add-on
request a snapshot of the active Visual Studio Code integrated terminal.

The extension listens only on the IPv4 loopback interface and authenticates
each request with a random token stored in the current Windows user's local
application-data directory. Terminal text is not logged or sent over the
network.

Install this extension together with the matching AccessibleTerminalViewer
NVDA add-on. Keep focus in the integrated terminal and press NVDA+Shift+V.
