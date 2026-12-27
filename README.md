<p align="center"><img src="docs/img/banner.jpg" alt="Elementals Tracker" width="100%"></p>

# Elementals Tracker – Fortnite Elementals Collection Tracker

The **Elementals Tracker** is a tool designed to help Fortnite players track, organize, and complete their Elementals collection automatically and efficiently.

The program runs in the background while you play, monitoring your Fortnite screen to detect newly discovered Elementals. Using image recognition technology, it identifies new Elementals and automatically updates your collection.

In addition to the PC version, Elementals Tracker also features a **mobile app**, allowing you to view, organize, and track your collection directly from your smartphone.

<p align="center"><img src="docs/img/collection.jpg" alt="Collection page" width="80%"></p>

## 1. Automatic Recognition

The program analyzes your Fortnite screen and detects when the message "NEW – ADDED TO COLLECTION" appears.

Using image recognition technology, it compares the displayed Elemental with the reference images stored in the program.

When an Elemental is successfully identified, it is automatically added to your collection without requiring manual registration.

It also reads the **"EXTRACTED SUCCESSFULLY"** message every time you extract, including when **several Elementals are extracted at once** (for example 3 together), and registers all of them.

If the tracker is not sure which Elemental it is, it never guesses: it shows the 3 closest matches in **Statistics → To confirm** so you can tap the right one.

<p align="center"><img src="docs/img/panel-home.jpg" alt="Tracker panel" width="80%"></p>

## 2. Mobile App

<p align="center"><img src="docs/img/mobile.jpg" alt="Mobile app" width="30%"> <img src="docs/img/mobile-grid.jpg" alt="Mobile collection" width="30%"></p>

Elementals Tracker also includes a mobile app, allowing you to track your Elementals collection directly from your smartphone.

The app offers several features:

- Create and manage multiple profiles.
- View all collected Elementals.
- Track your overall collection progress.
- Organize Elementals by rarity: Rare, Epic, Legendary, and Mythic.
- Access the Elementarium category.
- Explore collections organized by Fortnite seasons and chapters.
- View individual progress for each season.
- Search for Elementals by name or number.
- Filter by rarity, variants, and categories.
- Switch between grid and list views.
- Switch between Portuguese and English.
- Import progress from the tracker.
- Export your collection progress.
- Import progress manually.
- Select all Elementals.
- Reset your collection.

The app also displays your PC connection status, allowing you to see whether the computer is connected or disconnected.

This makes it easy to check and organize your collection through a mobile-friendly interface.

## 3. Organized Collection

<p align="center"><img src="docs/img/collection-grid.jpg" alt="Collection by rarity and variant" width="80%"></p>

All detected Elementals are displayed in a visual interface, organized by rarity:

- Rare
- Epic
- Legendary
- Mythic

You can also track the different variants of each Elemental:

- Normal
- Valuable
- Cursed
- Infinite

Each Elemental has its own identification and discovery status, making it easy to see which ones you have collected and which ones you still need to unlock.

The collection also displays progress using numbers and percentages, helping you track your journey toward completing 100%.

## 4. Seasonal Collection – Elementarium

Elementals Tracker includes a dedicated Elementarium section where players can explore collections organized by Fortnite seasons.

In this section, you can:

- View available seasons.
- Explore the Elementals belonging to each season.
- Track individual collection progress.
- See how many Elementals have been unlocked.
- Identify completed collections.
- Monitor your overall Elementarium progress.

Each season has its own visual presentation, including images, identification, and a progress bar.

This allows players to track their progress and see how much is left to complete every collection.

## 5. In-Game Overlay

The program includes an overlay system that allows you to track your collection without leaving Fortnite.

The overlay can display:

- Collection progress.
- Discovered Elementals.
- Recently unlocked Elementals.

You can customize its size, opacity, appearance, and position on your screen.

## 6. OBS Integration

Elementals Tracker includes an overlay for OBS Studio, allowing you to display your collection progress directly on your livestream.

This allows your viewers to follow your progress and see which Elementals you discover during your streams.

The overlay makes the experience more interactive, allowing your audience to follow your journey toward completing every collection.

## 7. Synchronization and Profiles

Your collection is saved locally on your computer, allowing you to keep your progress between gaming sessions.

The program also supports multiple profiles and automatic detection of changes to your Fortnite account.

On the mobile interface, you can also select and manage different profiles, as well as check your computer's connection status.

The system also allows you to import and export collection progress, making it easier to transfer and preserve your data.

**Sign in with Google (optional):** open *Cloud sync* on the collection page and choose *Sign in with Google*. Your marks are then saved to your account and stay the same on your PC and phone. Only the marks are stored (no name or photo), and you can sign out at any time.


**Elementals Market (tab "Mercado").** A public community feed inside the page: posts (looking for / to trade / help), images, comments, likes, share links, reports, search and filters, a trade collection that can be rendered as an image, collection comparison and an admin panel. It runs on Firebase (anonymous sign-in + Firestore). To enable it: turn on Anonymous sign-in in Firebase Authentication, paste `elementais-tracker/firestore.rules` into the Firestore rules (set the admin e-mail first) and publish.

## 8. Manual Controls

If necessary, you can manually mark Elementals, change the status of their variants, and track your collection progress directly through the interface.

Additional options include selecting all Elementals, importing progress, exporting data, and resetting your collection.

## 9. Customization

The program offers several customization options:

- Portuguese and English language support.
- Full or simplified overlay.
- Adjustable transparency.
- Adjustable overlay size.
- Custom overlay positioning.
- Keyboard shortcuts.
- Grid or list collection views.
- Search by name or identification number.
- Custom filters.
- Organization by rarity and season.

## Main Goal

The goal of **Elementals Tracker** is to make collecting Elementals in Fortnite easier, more organized, and more interactive.

With automatic recognition, a mobile app, seasonal organization, progress tracking, and OBS integration, players can manage their collections in a practical and efficient way.

Whether on PC while playing or on mobile while checking your discoveries, Elementals Tracker provides a complete experience for anyone looking to unlock and collect every Fortnite Elemental.

## Main Keyboard Shortcuts

| Shortcut | Function |
|---|---|
| Ctrl + Shift + O | Show/Hide Overlay |
| Ctrl + Shift + L | Lock/Unlock Overlay |

## One of Its Biggest Advantages

You don't need to manually register every Elemental!

Whenever the program successfully recognizes a new discovery notification in Fortnite, it automatically updates your collection.

And with the mobile app, you can also check your progress, explore seasons, organize your Elementals, and track your journey toward completing 100% of your collection.

**Elementals Tracker – Your Fortnite Elementals Collection, All in One Place!**

## 5. Statistics and Backup

The panel has a **Statistics** tab: elementals per day (last 14 days), today / last 7 days / this session, a list of what is still missing by rarity, undo the last one, export / import a backup and a picture to share your progress.

<p align="center"><img src="docs/img/panel-stats.jpg" alt="Statistics" width="80%"></p>

## 6. Themes

Several themes for the panel and the page, including the new **Infinity** theme (nebula background and glowing infinity symbol), plus Purple, Light, Christmas, New Year, Easter and more.

<p align="center"><img src="docs/img/themes.jpg" alt="Themes" width="85%"></p>

## Instalador completo (Windows)

Na página **Releases** há o `Elementais-Setup.exe`: leva o Python e tudo o que o programa precisa, por isso não é preciso instalar mais nada. É construído automaticamente pelo GitHub (`.github/workflows/windows.yml`) sempre que se cria uma tag `v*`.
