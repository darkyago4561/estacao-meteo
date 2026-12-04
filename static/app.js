const socket = io();

let graficoTemp = null;
let labelsTemp = [];
let valoresTemp = [];

socket.on('status_serial', (data) => {
    const el = document.getElementById('status-serial');
    if (data.conectado) {
        el.textContent = `✅ micro:bit conectado em ${data.porta}`;
        el.style.color = '#2ecc71';
    } else {
        el.textContent = `❌ micro:bit desconectado${data.erro ? ' - ' + data.erro : ''}`;
        el.style.color = '#e74c3c';
    }
});

socket.on('novo_dado', (dados) => {
    document.getElementById('temp').textContent = dados.temperatura !== null ? dados.temperatura + ' °C' : '-- °C';
    document.getElementById('umid').textContent = dados.umidade !== null ? dados.umidade + ' %' : '-- %';
    document.getElementById('press').textContent = dados.pressao !== null ? dados.pressao + ' hPa' : '-- hPa';
    document.getElementById('luz').textContent = dados.luminosidade !== null ? dados.luminosidade : '--';
    document.getElementById('hora').textContent = dados.atualizado_em || '--';

    if (dados.temperatura !== null) {
        const agora = new Date().toLocaleTimeString('pt-BR', {hour: '2-digit', minute:'2-digit'});
        labelsTemp.push(agora);
        valoresTemp.push(dados.temperatura);
        if (labelsTemp.length > 20) {
            labelsTemp.shift();
            valoresTemp.shift();
        }
        atualizarGrafico();
    }
});

function initGrafico() {
    const ctx = document.getElementById('graficoTemp').getContext('2d');
    graficoTemp = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labelsTemp,
            datasets: [{
                label: 'Temperatura (°C)',
                data: valoresTemp,
                borderColor: '#3498db',
                backgroundColor: 'rgba(52, 152, 219, 0.1)',
                fill: true,
                tension: 0.3
            }]
        },
        options: {
            responsive: true,
            scales: {
                y: { beginAtZero: false }
            }
        }
    });
}

function atualizarGrafico() {
    if (!graficoTemp) return;
    graficoTemp.data.labels = labelsTemp;
    graficoTemp.data.datasets[0].data = valoresTemp;
    graficoTemp.update();
}

fetch('/api/historico')
    .then(r => r.json())
    .then(dados => {
        dados.forEach(d => {
            if (d.temperatura !== null) {
                labelsTemp.push(d.atualizado_em || '--');
                valoresTemp.push(d.temperatura);
            }
        });
        if (labelsTemp.length > 20) {
            labelsTemp.splice(0, labelsTemp.length - 20);
            valoresTemp.splice(0, valoresTemp.length - 20);
        }
        initGrafico();
    });

function carregarChat() {
    fetch('/api/chat')
        .then(r => r.json())
        .then(lista => {
            const container = document.getElementById('chat-mensagens');
            container.innerHTML = '';
            lista.forEach(m => {
                const div = document.createElement('div');
                div.className = 'msg';
                div.innerHTML = `<strong>${m.usuario}</strong> [${m.hora}]: ${m.texto}`;
                container.appendChild(div);
            });
            container.scrollTop = container.scrollHeight;
        });
}

function enviarChat() {
    const usuario = document.getElementById('chat-usuario').value || 'Anônimo';
    const texto = document.getElementById('chat-texto').value;
    if (!texto) return;

    fetch('/api/chat', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({usuario, texto})
    }).then(() => {
        document.getElementById('chat-texto').value = '';
        carregarChat();
    });
}

socket.on('novo_chat', carregarChat);

document.getElementById('chat-texto').addEventListener('keypress', (e) => {
    if (e.key === 'Enter') enviarChat();
});

carregarChat();
setInterval(carregarChat, 5000);

initGrafico();