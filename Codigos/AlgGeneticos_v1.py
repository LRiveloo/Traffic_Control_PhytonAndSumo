
import os 
import sys
import traci 
import xml.etree.ElementTree as ET 
import time 
import random 

#Estabelecer o caminho para o SUMO
if 'SUMO_HOME' in os.environ:
    tools = os.path.join(os.environ['SUMO_HOME'], 'tools')
    sys.path.append(tools)
else:
    sys.exit("Por favor, declare a variável de ambiente 'SUMO_HOME'")

# Aponta para a sua pasta
os.chdir(r'C:\Users\User\Documents\ProjetoAlgSemaforos\PrimeirosTestes\ingolstadt21')

# Definir configuração do SUMO
Sumo_binary = 'sumo' 
Sumo_config_file = 'ingolstadt21.sumocfg' 

# Step 4: Definir Opções de Offset (O nosso "Alfabeto Genético")
offset_options = [0, 5, 10, 15, 20, 25, 30]

# --- PARÂMETROS DO ALGORITMO GENÉTICO ---
TAMANHO_POPULACAO = 30     
NUM_GERACOES = 5          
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
        '--no-step-log', 'true'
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

# O Motor Genético

def criar_individuo(base=None):
    """Cria um indivíduo aleatório ou faz uma leve mutação na base (Guloso)"""
    if base is None:
        # Cria uma lista 100% aleatória escolhendo das opções válidas
        return [random.choice(offset_options) for _ in range(21)]
    else:
        # Pega a base e muda alguns pontos (para criar diversidade)
        novo = list(base)
        for i in range(len(novo)):
            if random.random() < 0.2: 
                novo[i] = random.choice(offset_options)
        return novo

def cruzar(pai, mae):
    """Crossover Uniforme: Para cada semáforo, joga uma moeda para decidir se herda do pai ou da mãe"""
    filho = []
    for i in range(len(pai)):
        if random.random() < 0.5:
            filho.append(pai[i])
        else:
            filho.append(mae[i])
    return filho

def mutar(individuo):
    """Dá uma chance de um semáforo assumir um valor completamente novo"""
    for i in range(len(individuo)):
        if random.random() < TAXA_MUTACAO:
            individuo[i] = random.choice(offset_options)
    return individuo

def selecao_torneio(populacao, aptidoes):
    """Sorteia 3 indivíduos e retorna o melhor deles para ser um 'Pai'"""
    selecionados = random.sample(list(zip(populacao, aptidoes)), 3)
    # Ordena pelo menor tempo de espera
    selecionados.sort(key=lambda x: x[1])
    return selecionados[0][0]

# Estrutura Principal e Leitura
print("="*60)
print("INICIANDO ALGORITMO GENÉTICO (GA)")
print("="*60)

traci.start([Sumo_binary, '-c', Sumo_config_file])
list_of_tlsw = traci.trafficlight.getIDList()
traci.close()

# Criação da População Inicial
print("Criando Geração Inicial (Semente Gulosa + Aleatórios)...")
populacao = []
for _ in range(TAMANHO_POPULACAO):
    populacao.append(criar_individuo(None))
melhor_tempo_global = float('inf')
melhor_individuo_global = None

# O Loop de Gerações (Evolução)
for geracao in range(NUM_GERACOES):
    print(f"\n--- GERAÇÃO {geracao + 1}/{NUM_GERACOES} ---")
    
    #Avalia todo mundo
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
    
    #ELITISMO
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
print("\n" + "="*60)
print("OTIMIZAÇÃO GENÉTICA CONCLUÍDA")
print(f"Recorde Absoluto de Tempo de Espera: {melhor_tempo_global:.2f}s")
print("Cromossomo (Offsets) Vencedor:")
for i in range(len(list_of_tlsw)):
    pseudo_nome = f"Semáforo_{i + 1}"
    print(f"  - {pseudo_nome}: {melhor_individuo_global[i]}s (ID Real: {list_of_tlsw[i]})")
print("="*60)