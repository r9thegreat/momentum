document.addEventListener('DOMContentLoaded', () => {
    // Function to show a notification
    function showNotification(message, isError = false) {
        const notification = document.getElementById('notification');
        const messageElement = document.getElementById('notification-message');

        if (!notification || !messageElement) return;

        // Set message and style
        messageElement.textContent = message;
        notification.classList.remove('bg-green-500', 'bg-red-500', 'hidden', 'translate-x-full');
        if (isError) {
            notification.classList.add('bg-red-500', 'text-white');
        } else {
            notification.classList.add('bg-green-500', 'text-white');
        }
        
        // Animate in
        setTimeout(() => {
            notification.classList.remove('translate-x-full');
        }, 10);


        // Hide after 3 seconds
        setTimeout(() => {
            notification.classList.add('translate-x-full');
            setTimeout(() => {
                 notification.classList.add('hidden');
            }, 500); // Wait for transition to finish
        }, 3000);
    }

    // Attach event listeners to all trade buttons
    const tradeButtons = document.querySelectorAll('.trade-btn');
    tradeButtons.forEach(button => {
        button.addEventListener('click', async () => {
            const action = button.dataset.action;
            const contractType = button.dataset.type;
            const tradeInterface = document.getElementById('trade-interface');
            const marketId = tradeInterface.dataset.marketId;
            const quantityInputId = action.toLowerCase() + '-quantity';
            const quantity = document.getElementById(quantityInputId).value;

            if (!quantity || parseInt(quantity) <= 0) {
                showNotification('Please enter a valid quantity.', true);
                return;
            }

            try {
                const response = await fetch('/trade', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({
                        market_id: marketId,
                        contract_type: contractType,
                        quantity: quantity,
                        action: action
                    }),
                });

                const result = await response.json();

                if (result.success) {
                    showNotification(result.message);
                    // Reload the page to show updated balance and prices
                    setTimeout(() => window.location.reload(), 1000);
                } else {
                    showNotification(result.message, true);
                }
            } catch (error) {
                showNotification('A network error occurred. Please try again.', true);
            }
        });
    });

    // --- Price Chart Logic ---
    const priceChartCanvas = document.getElementById('priceChart');
    if (priceChartCanvas) {
        // Get the raw data from the canvas attributes
        const rawLabels = priceChartCanvas.dataset.labels;
        const rawPrices = priceChartCanvas.dataset.prices;
        const chartContainer = document.getElementById('chart-container');

        // --- ADD THESE LINES FOR DEBUGGING ---
        console.log("Raw labels string from HTML:", rawLabels);
        console.log("Raw prices string from HTML:", rawPrices);
        // ------------------------------------

        // FIXED: Check if the string exists and has content before parsing.
        // If not, default to an empty array [].
        // A valid empty JSON array "[]" has a length of 2.
        const labels = (rawLabels && rawLabels.length > 2) ? JSON.parse(rawLabels) : [];
        const prices = (rawPrices && rawPrices.length > 2) ? JSON.parse(rawPrices) : [];

        // This check now works correctly because `labels` will be an empty array instead of crashing
        if (labels.length > 0 && prices.length > 0) {
            const data = {
                labels: labels,
                datasets: [{
                    label: 'YES Price',
                    backgroundColor: 'rgba(34, 197, 94, 0.2)',
                    borderColor: 'rgba(34, 197, 94, 1)',
                    data: prices,
                    fill: true,
                    tension: 0.1
                }]
            };

            const config = {
                type: 'line',
                data: data,
                options: {
                    responsive: true,
                    scales: {
                        y: {
                            beginAtZero: true,
                            max: 1.0,
                            ticks: {
                                // format y-axis labels as currency
                                callback: function(value, index, values) {
                                    return '$' + value.toFixed(2);
                                }
                            }
                        }
                    },
                    plugins: {
                        legend: {
                            display: false
                        },
                        tooltip: {
                            callbacks: {
                                label: function(context) {
                                    let label = context.dataset.label || '';
                                    if (label) {
                                        label += ': ';
                                    }
                                    if (context.parsed.y !== null) {
                                        label += new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(context.parsed.y);
                                    }
                                    return label;
                                }
                            }
                        }
                    }
                }
            };

            new Chart(priceChartCanvas, config);
        } else if (chartContainer) {
            // This fallback message will now be displayed correctly
            chartContainer.innerHTML = '<p class="text-center text-gray-500">No price history available. Make a trade to start the chart.</p>';
        }
    }
});