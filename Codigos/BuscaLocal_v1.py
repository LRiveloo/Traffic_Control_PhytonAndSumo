# Step 1: Adicionar módulos
import os 
import sys
import copy
import traci 
import xml.etree.ElementTree as ET 
import time 

#Estabelecer o caminho para o SUMO
if 'SUMO_HOME' in os.environ:
    tools = os.path.join(os.environ['SUMO_HOME'], 'tools')
    sys.path.append(tools)
else:
    sys.exit("Por favor, declare a variável de ambiente 'SUMO_HOME'")

# Aponta para o caminho da rede
os.chdir(r'C:\Users\User\Documents\ProjetoAlgSemaforos\PrimeirosTestes\ingolstadt21')

#Definir configuração do SUMO
Sumo_binary = 'sumo' 
Sumo_config_file = 'ingolstadt21.sumocfg' 

#Definir Opções de Offset
offset_options = [0, 5, 10, 15, 20, 25, 30]

#Função do Motor de Simulação
def run_simulation(offsets, lista_semaforos, id_rodada="local"):
    """Usa o método de PhaseDuration e lê o resultado via XML de forma estável"""
    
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
    
    # Loop de simulação na velocidade máxima
    while traci.simulation.getMinExpectedNumber() > 0:
        traci.simulationStep()
            
    traci.close()
    
    # Respiro obrigatório para evitar o erro de conexão do SUMO
    time.sleep(0.5)
    
    total_waiting_time = 0
    
    # Leitura limpa do XML
    if os.path.exists(xml_filename):
        try:
            tree = ET.parse(xml_filename)
            root = tree.getroot()
            for trip in root.findall('tripinfo'):
                total_waiting_time += float(trip.get('waitingTime', 0))
        except Exception as e:
            print(f"Erro ao processar o arquivo XML: {e}")
        finally:
            try:
                os.remove(xml_filename)
            except OSError:
                pass
                
    return total_waiting_time

#Lógica Inalterada de Geração de Vizinhos
def get_neighbors(state, lista_semaforos):
    """Gera vizinhos alterando apenas UMA casa para frente (+5) ou para tras (-5)"""
    neighbors = []
    
    for i in range(len(state)):
        valor_atual = state[i]
        
        # muda uma casa para tras (-5)
        if valor_atual >= 5:
            novo_estado_menos = list(state)
            novo_estado_menos[i] = valor_atual - 5
            neighbors.append(novo_estado_menos)
            
        # muda uma casa para frente (+5)
        if valor_atual <= 25:
            novo_estado_mais = list(state)
            novo_estado_mais[i] = valor_atual + 5
            neighbors.append(novo_estado_mais)
                
    return neighbors

#Estrutura Principal e Leitura
print("="*60)
print("INICIANDO BUSCA LOCAL (HILL CLIMBING)")
print("="*60)

# ==========================================
# INÍCIO DO CRONÔMETRO
# ==========================================
tempo_inicio_execucao = time.time()

traci.start([Sumo_binary, '-c', Sumo_config_file])
list_of_tlsw = traci.trafficlight.getIDList()
traci.close()

#VETOR ORIUNDO DO RESULTADO DO NOSSO ALG GULOSO
semente_gulosa = [0, 0, 15, 0, 5, 0, 0, 15, 0, 10, 0, 0, 0, 0, 0, 0, 5, 0, 0, 0, 0]

#Uma pequena trava de segurança 
if len(semente_gulosa) != len(list_of_tlsw):
    sys.exit(f"ERRO: O mapa tem {len(list_of_tlsw)} semáforos, mas você colocou {len(semente_gulosa)} valores na lista.")

#O Loop da Busca Local
#Usamos um nome curto para não quebrar no Windows com caminhos longos de arquivo
current_cost = run_simulation(semente_gulosa, list_of_tlsw, "inicial_hill")
print(f"Estado Inicial (Vindo do Guloso) -> Custo: {current_cost:.2f}s\n")

passo = 1
while True:
    print(f"\n--- PASSO {passo} (Analisando Vizinhança) ---")
    
    vizinhos = get_neighbors(semente_gulosa, list_of_tlsw)
    print(f"  Gerados {len(vizinhos)} estados vizinhos. Começando as simulações...\n")
    
    melhor_custo_vizinho = float('inf')
    melhor_estado_vizinho = None
    
    for idx, vizinho in enumerate(vizinhos):
        
        # Cria um ID curto e dinâmico para o XML deste vizinho
        nome_unico = f"passo{passo}_vizinho{idx}"
        custo_vizinho = run_simulation(vizinho, list_of_tlsw, nome_unico)
        
        print(f"    [{idx + 1}/{len(vizinhos)}] Testou variação -> Custo: {custo_vizinho:.2f}s", end="")
        
        if custo_vizinho < melhor_custo_vizinho:
            melhor_custo_vizinho = custo_vizinho
            melhor_estado_vizinho = vizinho
            print(" (🌟 Melhor da rodada até agora!)")
        else:
            print("")
            
    print("\n  >> RESUMO DO PASSO:")
    if melhor_custo_vizinho < current_cost:
        diferenca = current_cost - melhor_custo_vizinho
        print(f"  -> SUCESSO! Achamos um caminho melhor. Custo reduziu em {diferenca:.2f}s.")
        print(f"  -> Novo tempo recorde: {melhor_custo_vizinho:.2f}s\n")
        
        semente_gulosa = melhor_estado_vizinho
        current_cost = melhor_custo_vizinho
        passo += 1
    else:
        print("  -> Nenhum vizinho conseguiu melhorar o tempo atual.")
        print("  -> Fundo do vale alcançado! (Ótimo Local)")
        break

#Finalização (Com Pseudo-nomes e IDs Reais)
# ==========================================
# FIM DO CRONÔMETRO E CÁLCULO
# ==========================================
tempo_fim_execucao = time.time()
tempo_total_segundos = tempo_fim_execucao - tempo_inicio_execucao
minutos = int(tempo_total_segundos // 60)
segundos = int(tempo_total_segundos % 60)

print("="*60)
print("OTIMIZAÇÃO DE BUSCA LOCAL CONCLUÍDA")
print(f"Tempo de Espera Final: {current_cost:.2f}s")
print(f"Tempo Total de Execução: {minutos}m {segundos}s") # Exibindo o tempo de execução
print("Offsets Finais Aperfeiçoados:")
for i in range(len(list_of_tlsw)):
    pseudo_nome = f"Semáforo_{i + 1}"
    print(f"  - {pseudo_nome}: {semente_gulosa[i]}s (ID Real: {list_of_tlsw[i]})")
print("="*60)