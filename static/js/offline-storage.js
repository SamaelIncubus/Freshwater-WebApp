// Declaration of Constants
const DATABASE_NAME = "PlentyOfFreshDB";
const DATABASE_VERSION = 1;
const STORE_NAME = "species";

// Open the browser's IndexedDB database.
function openDatabase() {
    return new Promise((resolve, reject) => {
        const request = indexedDB.open(
            DATABASE_NAME,
            DATABASE_VERSION
        );

        request.onupgradeneeded = function (event) {
            const db = event.target.result;

            if (!db.objectStoreNames.contains(STORE_NAME)) {
                db.createObjectStore(STORE_NAME, {
                    keyPath: "species_id"
                });
            }
        };

        request.onsuccess = function (event) {
            resolve(event.target.result);
        };

        request.onerror = function () {
            reject(request.error);
        };
    });
}

// Save all species records into IndexedDB.
async function saveSpecies(speciesList) {
    const db = await openDatabase();

    return new Promise((resolve, reject) => {
        const transaction = db.transaction(
            STORE_NAME,
            "readwrite"
        );

        const store = transaction.objectStore(STORE_NAME);

        // Remove old records before saving the latest catalogue.
        store.clear();

        speciesList.forEach(species => {
            store.put(species);
        });

        transaction.oncomplete = function () {
            db.close();
            resolve();
        };

        transaction.onerror = function () {
            db.close();
            reject(transaction.error);
        };

        transaction.onabort = function () {
            db.close();
            reject(transaction.error);
        };
    });
}

// Read saved species records from IndexedDB.
async function getSavedSpecies() {
    const db = await openDatabase();

    return new Promise((resolve, reject) => {
        const transaction = db.transaction(
            STORE_NAME,
            "readonly"
        );

        const store = transaction.objectStore(STORE_NAME);
        const request = store.getAll();

        request.onsuccess = function () {
            resolve(request.result);
        };

        request.onerror = function () {
            reject(request.error);
        };

        transaction.oncomplete = function () {
            db.close();
        };
    });
}

// Retrieve the latest catalogue from Flask and save it locally.
async function loadOfflineSpecies() {
    try {
        const response = await fetch("/api/offline-species");

        if (!response.ok) {
            throw new Error("Could not retrieve catalogue data.");
        }

        const speciesList = await response.json();

        await saveSpecies(speciesList);

        console.log(
            "Catalogue saved to IndexedDB:",
            speciesList.length,
            "species"
        );

    } catch (error) {
        console.log(
            "Unable to update catalogue. Checking saved data..."
        );

        try {
            const savedSpecies = await getSavedSpecies();

            console.log(
                "Species available in offline storage:",
                savedSpecies
            );

        } catch (databaseError) {
            console.error(
                "Could not read IndexedDB:",
                databaseError
            );
        }
    }
}

// Run when the script loads.
loadOfflineSpecies();
