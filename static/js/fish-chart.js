/**
 * Follow the guide: https://observablehq.com/@d3/horizontal-bar-chart/2 
 */

// Chart dimensions
const barHeight = 35;
const margin = {
    top: 45,
    right: 100,
    bottom: 45,
    left: 190
};

const width = 1100;

// Select chart container
const container = d3.select("#fish-chart");

// Create SVG
const svg = container
    .append("svg")
    .attr("width", "100%")
    .attr("viewBox", `0 0 ${width} 500`)
    .attr("style", "max-width: 100%; height: auto; font: 12px sans-serif;");

// Chart area
const chart = svg.append("g");

// Tooltip
const tooltip = d3.select("body")
    .append("div")
    .attr("class", "fish-tooltip")
    .style("opacity", 0);


// LOAD DATA
fetch("/api/fish-lengths")
    .then(response => {
        if (!response.ok) {
            throw new Error("Could not load fish data");
        }
        return response.json();
    })
    .then(data => {

        data.forEach(d => {
            d.average_length = +d.average_length;
            d.fish_count = +d.fish_count;
        });

        const species = [...new Set(
            data.map(d => d.species)
        )].sort();

        const locations = [...new Set(
            data.map(d => d.location)
        )].sort();

        // FILTERS
        const locationFilter =
            d3.select("#location-filter");

        const speciesFilter =
            d3.select("#species-filter");

        locationFilter.selectAll("option")
            .data(["All locations", ...locations])
            .join("option")
            .attr("value", d => d)
            .text(d => d);

        speciesFilter.selectAll("option")
            .data(["All species", ...species])
            .join("option")
            .attr("value", d => d)
            .text(d => d);

        // UPDATE CHART
        function updateChart() {

            const selectedLocation =
                locationFilter.property("value");

            const selectedSpecies =
                speciesFilter.property("value");

            // Filter data by location and species
            const filteredData = data.filter(d => {

                const locationMatch =
                    selectedLocation === "All locations" ||
                    d.location === selectedLocation;

                const speciesMatch =
                    selectedSpecies === "All species" ||
                    d.species === selectedSpecies;

                return locationMatch && speciesMatch;
            });

            // PREPARE CHART DATA
            let chartData;

            if (selectedSpecies === "All species") {

                // One bar per species
                // Average length across selected locations
                chartData = species.map(speciesName => {

                    const records = filteredData.filter(
                        d => d.species === speciesName
                    );

                    const totalFish = d3.sum(
                        records, d => d.fish_count
                    );

                    const totalLength = d3.sum(
                        records,
                        d => d.average_length * d.fish_count
                    );

                    return {
                        name: speciesName,
                        average_length: totalFish
                            ? totalLength / totalFish
                            : 0,
                        fish_count: totalFish
                    };

                }).filter(d => d.fish_count > 0);

            } else {

                // One bar per location for selected species
                chartData = filteredData.map(d => ({
                    name: d.location,
                    species: d.species,
                    average_length: d.average_length,
                    fish_count: d.fish_count
                }));
            }

            // Sort longest to shortest
            chartData.sort(
                (a, b) => b.average_length - a.average_length
            );

            // DIMENSIONS
            const marginTop = 45;
            const marginBottom = 50;
            const chartHeight = chartData.length * barHeight;

            const height =
                chartHeight + marginTop + marginBottom;

            svg.attr("viewBox", `0 0 ${width} ${height}`);

            // SCALES
            const x = d3.scaleLinear()
                .domain([
                    0,
                    d3.max(chartData, d => d.average_length) || 1
                ])
                .nice()
                .range([margin.left, width - margin.right]);

            const y = d3.scaleBand()
                .domain(chartData.map(d => d.name))
                .rangeRound([
                    marginTop,
                    height - marginBottom
                ])
                .padding(0.1);

            // BARS
            const bars = chart.selectAll(".fish-bar")
                .data(chartData, d => d.name)
                .join(
                    enter => enter.append("rect")
                        .attr("class", "fish-bar"),
                    update => update,
                    exit => exit.remove()
                )
                .attr("x", x(0))
                .attr("y", d => y(d.name))
                .attr("width", d =>
                    x(d.average_length) - x(0)
                )
                .attr("height", y.bandwidth())
                .attr("fill", "#123C35")
                .attr("rx", 3)
                .on("mouseover", function (event, d) {

                    tooltip
                        .style("opacity", 1)
                        .html(`
                            <strong>${d.name}</strong><br>
                            Average length: ${d.average_length.toFixed(1)} mm<br>
                            Number of fish: ${d.fish_count}
                        `)
                        .style("left", (event.pageX + 12) + "px")
                        .style("top", (event.pageY - 30) + "px");
                })
                .on("mousemove", function (event) {
                    tooltip
                        .style("left", (event.pageX + 12) + "px")
                        .style("top", (event.pageY - 30) + "px");
                })
                .on("mouseout", function () {
                    tooltip.style("opacity", 0);
                });

            // VALUE LABELS
            chart.selectAll(".length-label")
                .data(chartData, d => d.name)
                .join("text")
                .attr("class", "length-label")
                .attr("x", d => {
                    const barWidth = x(d.average_length) - x(0);

                    // Put label inside long bars
                    // Put label outside very short bars
                    return barWidth < 65
                        ? x(d.average_length) + 6
                        : x(d.average_length) - 8;
                })
                .attr("y", d =>
                    y(d.name) + y.bandwidth() / 2
                )
                .attr("dy", "0.35em")
                .attr("text-anchor", d =>
                    (x(d.average_length) - x(0)) < 65
                        ? "start"
                        : "end"
                )
                .attr("fill", d =>
                    (x(d.average_length) - x(0)) < 65
                        ? "black"
                        : "white"
                )
                .attr("font-weight", "bold")
                .text(d =>
                    `${d.average_length.toFixed(1)} mm`
                );

            // X AXIS
            chart.selectAll(".x-axis")
                .data([null])
                .join("g")
                .attr("class", "x-axis")
                .attr("transform",
                    `translate(0, ${height - marginBottom})`)
                .call(
                    d3.axisBottom(x)
                        .ticks(8)
                        .tickFormat(d => `${d} mm`)
                );

            // Y AXIS
            chart.selectAll(".y-axis")
                .data([null])
                .join("g")
                .attr("class", "y-axis")
                .attr("transform",
                    `translate(${margin.left}, 0)`)
                .call(
                    d3.axisLeft(y)
                        .tickSizeOuter(0)
                );


            // CHART TITLE
            chart.selectAll(".chart-title")
                .data([null])
                .join("text")
                .attr("class", "chart-title")
                .attr("x", width / 2)
                .attr("y", 20)
                .attr("text-anchor", "middle")
                .attr("font-size", "16px")
                .attr("font-weight", "bold")
                .text("Average fish length");

        }

        // Initial chart
        updateChart();

        // Filter events
        locationFilter.on("change", updateChart);
        speciesFilter.on("change", updateChart);

    })
    .catch(error => {
        console.error("Error loading fish data:", error);

        container.append("p")
            .text("Unable to load fish data.");
    });
