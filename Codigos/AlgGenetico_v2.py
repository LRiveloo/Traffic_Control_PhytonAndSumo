
import os 
import sys
import traci 
import xml.etree.ElementTree as ET 
import time 
import random 
SEMENTE_FIXA = 42
random.seed(SEMENTE_FIXA)

#Estabelecer o caminho para o SUMO
if 'SUMO_HOME' in os.environ:
    tools = os.path.join(os.environ['SUMO_HOME'], 'tools')
    sys.path.append(tools)
else:
    sys.exit("Por favor, declare a variável de ambiente 'SUMO_HOME'")
#cAMINHO DO ARQUIVO
os.chdir(r'C:\Users\User\Documents\ProjetoAlgSemaforos\PrimeirosTestes\ingolstadt21')

# Definir configuração do SUMO
Sumo_binary = 'sumo' 
Sumo_config_file = 'ingolstadt21.sumocfg' 

#Definir Opções de Offset 
offset_options = [0, 5, 10, 15, 20, 25, 30]

#PARÂMETROS DO ALGORITMO GENÉTICO
TAMANHO_POPULACAO = 15     
NUM_GERACOES = 40          
TAXA_MUTACAO = 0.15         
semente_gulosa = [0, 0, 15, 0, 5, 0, 0, 15, 0, 10, 0, 0, 0, 0, 0, 0, 5, 0, 0, 0, 0]

#Função do Motor de Simulação
def run_simulation(offsets, lista_semaforos, id_rodada="gen"):
    xml_filename = f'resultados_viagens_{id_rodada}.xml'
    
    traci.start([
        Sumo_binary, '-c', Sumo_config_file, 
        '--quit-on-end', 
        '--tripinfo-output', xml_filename,
        '--no-warnings', 'true',
        '--no-step-log', 'true',
        '--seed', str(SEMENTE_FIXA)
    ])
    
    for i in range(len(lista_semaforos)):
        if offsets[i] > 0:
            traci.trafficlight.setPhaseDuration(lista_semaforos[i], offsets[i]) 
    
    while traci.simulation.getMinExpectedNumber() > 0:
        traci.simulationStep()
            
    traci.close()
    time.sleep(0.5)
    
    total_waiting_time = 0
    if os.path.exists(xml_filename):
        try:
            tree = ET.parse(xml_filename)
            root = tree.getroot()
            for trip in root.findall('tripinfo'):
                total_waiting_time += float(trip.get('waitingTime', 0))
        except Exception:
            pass
        finally:
            try:
                os.remove(xml_filename)
            except OSError:
                pass
                
    return total_waiting_time

#Função de criação dos individuos iniciais
def criar_individuo(base=None):
    """Cria um indivíduo aleatório ou faz uma leve mutação na base (Guloso)"""
    if base is None:
        # Cria uma lista 100% aleatória escolhendo das opções válidas
        return [random.choice(offset_options) for _ in range(21)]
    else:
        # Pega a base e muda alguns pontos (para criar diversidade)
        novo = list(base)
        for i in range(len(novo)):
            if random.random() < 0.2: # 20% de chance de alterar este gene na criação
                novo[i] = random.choice(offset_options)
        return novo

def cruzar(pai, mae):
    """Crossover de 1 Ponto (Preserva blocos de semáforos juntos)"""
    # Escolhe um ponto aleatório para cortar o vetor de resultados
    ponto_de_corte = random.randint(1, len(pai) - 1)
    
    # O filho herda um bloco contínuo do pai e um bloco contínuo da mãe
    filho = pai[:ponto_de_corte] + mae[ponto_de_corte:]
    return filho

def mutar(individuo):
    for i in range(len(individuo)):
        if random.random() < TAXA_MUTACAO:
            # Em vez de um valor aleatório, ele soma ou subtrai 5 do valor atual
            passo = random.choice([-5, 5])
            novo_valor = individuo[i] + passo
            
            # Mantém dentro do limite de 0 a 30
            if novo_valor < 0: novo_valor = 0
            if novo_valor > 30: novo_valor = 30
                
            individuo[i] = novo_valor
    return individuo

def selecao_torneio(populacao, aptidoes):
    selecionados = random.sample(list(zip(populacao, aptidoes)), 2)
    selecionados.sort(key=lambda x: x[1])
    return selecionados[0][0]

#Estrutura Principal e Leitura
print("="*60)
print("INICIANDO ALGORITMO GENÉTICO (GA)")
print("="*60)

tempo_inicio_execucao = time.time()

traci.start([Sumo_binary, '-c', Sumo_config_file])
list_of_tlsw = traci.trafficlight.getIDList()
traci.close()

# Criação da População Inicial
print("Criando Geração Inicial (Semente Gulosa + Aleatórios)...")
populacao = []
for _ in range(TAMANHO_POPULACAO):
    populacao.append(criar_individuo(semente_gulosa))
melhor_tempo_global = float('inf')
melhor_individuo_global = semente_gulosa

#O Loop de Gerações (Evolução)
for geracao in range(NUM_GERACOES):
    print(f"\n--- GERAÇÃO {geracao + 1}/{NUM_GERACOES} ---")
    
    # 1. Avalia todo mundo
    aptidoes = []
    for idx, individuo in enumerate(populacao):
        nome_unico = f"gen{geracao}_ind{idx}"
        custo = run_simulation(individuo, list_of_tlsw, nome_unico)
        aptidoes.append(custo)
        print(f"  Indivíduo {idx+1}/{TAMANHO_POPULACAO} -> Tempo: {custo:.2f}s")
        
        # Salva o recorde absoluto
        if custo < melhor_tempo_global:
            melhor_tempo_global = custo
            melhor_individuo_global = list(individuo)
            print("  (👑 Novo Recorde Global Encontrado!)")

    # Acha quem foi o melhor DESTA geração para o Elitismo
    indice_melhor_da_rodada = aptidoes.index(min(aptidoes))
    melhor_da_rodada = populacao[indice_melhor_da_rodada]
    
    print(f" >> Fim da Geração {geracao + 1}. Melhor tempo: {min(aptidoes):.2f}s")
    #Cria a nova geração
    nova_populacao = []
    # ELITISMO
    nova_populacao.append(list(melhor_da_rodada))
    #Preenche o resto da população cruzando os melhores
    while len(nova_populacao) < TAMANHO_POPULACAO:
        pai = selecao_torneio(populacao, aptidoes)
        mae = selecao_torneio(populacao, aptidoes)
        
        filho = cruzar(pai, mae)
        filho = mutar(filho)
        
        nova_populacao.append(filho)       
    # Substitui a população antiga pela nova para a próxima rodada
    populacao = nova_populacao

#Finalização
tempo_fim_execucao = time.time()
tempo_total_segundos = tempo_fim_execucao - tempo_inicio_execucao
minutos = int(tempo_total_segundos // 60)
segundos = int(tempo_total_segundos % 60)
print("\n" + "="*60)
print("OTIMIZAÇÃO GENÉTICA CONCLUÍDA")
print("="*60)
print("PARÂMETROS UTILIZADOS NO EXPERIMENTO:")
print(f"  - Semente (Seed): {SEMENTE_FIXA}")
print(f"  - Tamanho da População: {TAMANHO_POPULACAO} indivíduos")
print(f"  - Número de Gerações: {NUM_GERACOES}")
print(f"  - Taxa de Mutação: {TAXA_MUTACAO * 100:.0f}%")
print("-" * 60)
print("RESULTADOS OBTIDOS:")
print(f"  - Tempo Total de Execução: {minutos}m {segundos}s")
print(f"  - Recorde Absoluto de Tempo de Espera: {melhor_tempo_global:.2f}s")
print("\nCromossomo (Offsets) Vencedor:")
for i in range(len(list_of_tlsw)):
    pseudo_nome = f"Semáforo_{i + 1}"
    print(f"  - {pseudo_nome}: {melhor_individuo_global[i]}s (ID Real: {list_of_tlsw[i]})")
print("="*60)