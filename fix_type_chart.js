// رسم بياني حسب النوع - نسخة محدثة
function loadTypeChart() {
    fetch('/accounting/api/expenses/by-type')
        .then(response => response.json())
        .then(data => {
            const ctx = document.getElementById('typeChart').getContext('2d');
            new Chart(ctx, {
                type: 'bar',
                data: {
                    labels: data.labels,
                    datasets: [{
                        label: 'المصروفات',
                        data: data.data,
                        backgroundColor: 'rgba(231, 76, 60, 0.8)',
                        borderColor: 'rgba(231, 76, 60, 1)',
                        borderWidth: 2
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    layout: {
                        padding: {
                            bottom: 10
                        }
                    },
                    plugins: { legend: { display: false } },
                    scales: { 
                        y: { 
                            beginAtZero: true,
                            ticks: {
                                callback: function(value) {
                                    return (value / 1000) + 'ألف';
                                }
                            }
                        },
                        x: {
                            ticks: {
                                maxRotation: 0,
                                padding: 10
                            }
                        }
                    }
                }
            });
        })
        .catch(error => console.error('Error loading type chart:', error));
}
