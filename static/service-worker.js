// Declaration of Constants
const CACHE_NAME = "plenty-of-fresh-v3";

// Files needed to display the website.
const STATIC_FILES = [
    "/",
    "/catalogue/",
    "/static/css/style.css",
    "/static/js/offline-storage.js"
];

// Install the Service Worker and save catalogue content.
self.addEventListener("install", event => {
    event.waitUntil(
        cacheWebsiteContent()
    );

    self.skipWaiting();
});

async function cacheWebsiteContent() {
    const cache = await caches.open(CACHE_NAME);

    // Cache the essential website files.
    for (const file of STATIC_FILES) {
        try {
            const response = await fetch(file);

            if (response.ok) {
                await cache.put(file, response);
            }
        } catch (error) {
            console.log("Could not cache:", file);
        }
    }

    // Retrieve all species and their image/detail URLs.
    try {
        const response = await fetch("/api/offline-species");

        if (!response.ok) {
            throw new Error("Could not retrieve species.");
        }

        const speciesList = await response.json();

        // Save the individual detail pages.
        for (const fish of speciesList) {
            try {
                const detailResponse = await fetch(fish.detail_url);

                if (detailResponse.ok) {
                    await cache.put(
                        fish.detail_url,
                        detailResponse
                    );
                }
            } catch (error) {
                console.log(
                    "Could not cache detail page:",
                    fish.detail_url
                );
            }

            // Save each fish photograph.
            if (fish.image_url) {
                try {
                    const imageResponse = await fetch(fish.image_url);

                    if (imageResponse.ok) {
                        await cache.put(
                            fish.image_url,
                            imageResponse
                        );
                    }
                } catch (error) {
                    console.log(
                        "Could not cache image:",
                        fish.image_url
                    );
                }
            }
        }

        console.log(
            "Offline catalogue pages and images cached:",
            speciesList.length
        );

    } catch (error) {
        console.error(
            "Unable to cache the offline catalogue:",
            error
        );
    }
}

// Activate the new Service Worker.
self.addEventListener("activate", event => {
    event.waitUntil(
        (async () => {
            const cacheNames = await caches.keys();

            await Promise.all(
                cacheNames
                    .filter(name =>
                        name.startsWith("plenty-of-fresh-") &&
                        name !== CACHE_NAME
                    )
                    .map(name => caches.delete(name))
            );

            await self.clients.claim();
        })()
    );
});

// Handle requests when online and offline.
self.addEventListener("fetch", event => {
    const request = event.request;

    if (request.method !== "GET") {
        return;
    }

    const requestURL = new URL(request.url);

    // Only handle requests from this website.
    if (requestURL.origin !== self.location.origin) {
        return;
    }

    // For page navigation, try the network first.
    if (request.mode === "navigate") {
        event.respondWith(
            (async () => {
                try {
                    const response = await fetch(request);

                    if (response.ok) {
                        const cache = await caches.open(CACHE_NAME);

                        await cache.put(
                            request,
                            response.clone()
                        );
                    }

                    return response;

                } catch (error) {
                    const cachedPage = await caches.match(request);

                    if (cachedPage) {
                        return cachedPage;
                    }

                    // If the exact page is not cached,
                    // return the cached catalogue.
                    const cataloguePage = await caches.match(
                        "/catalogue/"
                    );

                    if (cataloguePage) {
                        return cataloguePage;
                    }

                    return new Response(
                        "You are offline. Please reconnect to the internet.",
                        {
                            status: 503,
                            headers: {
                                "Content-Type": "text/plain"
                            }
                        }
                    );
                }
            })()
        );

        return;
    }

    // For images, CSS and JavaScript, use the cache first.
    event.respondWith(
        (async () => {
            const cachedResponse = await caches.match(request);

            if (cachedResponse) {
                return cachedResponse;
            }

            try {
                const response = await fetch(request);

                if (response.ok) {
                    const cache = await caches.open(CACHE_NAME);

                    await cache.put(
                        request,
                        response.clone()
                    );
                }

                return response;

            } catch (error) {
                return new Response("", { status: 503 });
            }
        })()
    );
});
