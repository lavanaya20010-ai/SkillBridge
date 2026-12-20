
const sampleWorkers = [
    { name: "Suresh Kumar", skill: "Electrician", area: "Bengaluru", about: "Electrical repair and maintenance services." },
    { name: "Mahesh R", skill: "Plumber", area: "Mysuru", about: "Plumbing and water connection services." },
    { name: "Anitha M", skill: "Tailor", area: "Bengaluru", about: "Stitching and clothing alteration services." },
    { name: "Prakash S", skill: "Carpenter", area: "Mandya", about: "Furniture repair and woodwork services." },
    { name: "Ravi K", skill: "Painter", area: "Bengaluru", about: "Home painting and wall decoration services." },
    { name: "Imran P", skill: "Appliance Repair", area: "Mysuru", about: "Household appliance repair services." },
    { name: "Kavya R", skill: "Home Cleaner", area: "Bengaluru", about: "Home cleaning services." },
    { name: "Naveen H", skill: "Mechanic", area: "Mandya", about: "Vehicle repair and maintenance services." }
];

const icons = {
    "Electrician": "⚡",
    "Plumber": "🔧",
    "Tailor": "🧵",
    "Carpenter": "🪚",
    "Painter": "🎨",
    "Appliance Repair": "🛠️",
    "Home Cleaner": "🧹",
    "Mechanic": "🔩"
};

let workers = [];

const workerList = document.getElementById("workerList");
const noResults = document.getElementById("noResults");

// DISPLAY WORKERS
function displayWorkers(list) {
    if (!workerList) return;

    workerList.innerHTML = "";

    if (noResults) {
        noResults.hidden = list.length !== 0;
    }

    list.forEach(worker => {
        const card = document.createElement("div");
        card.className = "worker-card";

        const heading = document.createElement("h3");
        heading.textContent =
            (icons[worker.skill] || "👷") + " " + worker.name;

        const profession = document.createElement("p");
        profession.innerHTML = "<strong>Profession:</strong> ";
        profession.append(document.createTextNode(worker.skill));

        const location = document.createElement("p");
        location.innerHTML = "<strong>Location:</strong> ";
        location.append(document.createTextNode(worker.area));

        const tag = document.createElement("span");
        tag.textContent = worker.demo
            ? "Demo Profile"
            : "Registered Worker";

        const profileButton = document.createElement("button");
        profileButton.textContent = "View Profile";
        profileButton.addEventListener("click", () => viewProfile(worker));

        const contactButton = document.createElement("button");
        contactButton.textContent = "Request Service";
        contactButton.addEventListener("click", () => contactWorker(worker));

        card.append(
            heading,
            profession,
            location,
            tag,
            document.createElement("br"),
            profileButton,
            contactButton
        );

        workerList.appendChild(card);
    });
}

// LOAD WORKERS
async function loadWorkers() {
    try {
        const response = await fetch("/api/workers");

        if (!response.ok) {
            throw new Error("Unable to load workers");
        }

        const registeredWorkers = await response.json();

        // Change the database's Demo Worker display name.
        const realProfiles = registeredWorkers.map(worker => {
            if (
                worker.name &&
                worker.name.trim().toLowerCase() === "demo worker"
            ) {
                return {
                    ...worker,
                    name: "Arun Kumar",
                    skill: worker.skill || "Electrician",
                    area: worker.area || "Bengaluru",
                    about: "Electrical repair and maintenance services.",
                    demo: true
                };
            }

            return {
                ...worker,
                demo: false
            };
        });

        // Add named demonstration profiles.
        const demoProfiles = sampleWorkers.map(worker => ({
            ...worker,
            demo: true
        }));

        workers = [...realProfiles, ...demoProfiles];

        displayWorkers(workers);

    } catch (error) {
        workers = sampleWorkers.map(worker => ({
            ...worker,
            demo: true
        }));

        displayWorkers(workers);
        console.error(error);
    }
}

// SEARCH WORKERS
function searchWorkers() {
    const input = document.getElementById("searchInput");

    if (!input) return;

    const search = input.value.toLowerCase().trim();

    const filtered = workers.filter(worker =>
        worker.skill.toLowerCase().includes(search) ||
        worker.area.toLowerCase().includes(search) ||
        worker.name.toLowerCase().includes(search)
    );

    displayWorkers(filtered);

    document.getElementById("workers")?.scrollIntoView({
        behavior: "smooth"
    });
}

// FILTER BY SERVICE
function filterWorkers(skill) {
    const filtered = workers.filter(
        worker => worker.skill === skill
    );

    displayWorkers(filtered);

    document.getElementById("workers")?.scrollIntoView({
        behavior: "smooth"
    });
}

// SHOW ALL WORKERS
function showAllWorkers() {
    const input = document.getElementById("searchInput");

    if (input) {
        input.value = "";
    }

    displayWorkers(workers);

    document.getElementById("workers")?.scrollIntoView({
        behavior: "smooth"
    });
}

// VIEW PROFILE
function viewProfile(worker) {
    alert(
        "SKILLBRIDGE WORKER PROFILE\n\n" +
        "Name: " + worker.name +
        "\nProfession: " + worker.skill +
        "\nLocation: " + worker.area +
        "\nAbout: " +
        (worker.about || "Registered service professional.") +
        (worker.demo ? "\n\nDemonstration profile." : "")
    );
}

// REQUEST SERVICE
async function contactWorker(worker) {

    if (worker.demo) {
        alert(
            "This is a demonstration profile.\n\n" +
            "Service requests are available for registered workers only."
        );
        return;
    }

    try {
        const userResponse = await fetch("/api/me");

        if (!userResponse.ok) {
            alert("Please log in with your customer account.");
            window.location.href = "login.html?role=customer";
            return;
        }

        const user = await userResponse.json();

        if (user.role !== "customer") {
            alert("Please log in with a customer account to request a service.");
            return;
        }

        const description = prompt(
            "Describe the service you need from " + worker.name + ":"
        );

        if (description === null) return;

        if (!description.trim()) {
            alert("Please enter a service description.");
            return;
        }

        const response = await fetch("/api/requests", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                worker_id: worker.id,
                description: description.trim()
            })
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.message || "Request failed.");
        }

        alert(
            result.message +
            "\nRequest ID: " + result.request_id
        );

    } catch (error) {
        alert(error.message || "Unable to connect to the server.");
    }
}

// INITIALIZE HOMEPAGE
if (workerList) {
    loadWorkers();
}
