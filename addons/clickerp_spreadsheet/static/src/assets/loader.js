import { addSpreadsheetActionLazyLoader } from "@spreadsheet/assets_backend/spreadsheet_action_loader";

// Memuat bundle spreadsheet saat editor pertama kali dibuka, lalu aksi sebenarnya
// (didaftarkan ulang di bundle dengan `force: true`).
addSpreadsheetActionLazyLoader("clickerp_spreadsheet_editor");
