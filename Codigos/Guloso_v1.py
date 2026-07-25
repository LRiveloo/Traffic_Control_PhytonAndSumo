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

os.chdir(r'C:\Users\User\Documents\ProjetoAlgSemaforos\PrimeirosTestes\arterial4x4')

Sumo_binary = 'sumo' 
Sumo_config_file = 'arterial4x4.sumocfg' 

#Definir Opções de Offset (Defasagem forçada em segundos)
offset_options = [0, 5, 10, 15, 20, 25, 30]

#Função do Motor de Simulação
def run_simulation(offsets, lista_semaforos, id_rodada="inicial"):
    """Usa o método de PhaseDuration e lê o resultado via XML de forma estável"""
    
    xml_filename = f'resultados_viagens_{id_rodada}.xml'
    #Parametros de simulação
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
    # Espera meio segundo para o Windows fechar o processo do SUMO antigo
    time.sleep(0.5) 
    
    total_waiting_time = 0
    #Criar os arquivos XML que seram consultados posteriormente par validar resultados dos offsets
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

#Estrutura Principal e Leitura Automática
print("="*50)
print("INICIANDO OTIMIZAÇÃO GULOSA (Híbrida: XML + PhaseDuration)")
print("="*50)
#Inicio do contador de tempo de execução do codigo
tempo_inicio_execucao = time.time()

traci.start([Sumo_binary, '-c', Sumo_config_file])
list_of_tlsw = traci.trafficlight.getIDList()
traci.close()

print(f"Rede lida com sucesso! Encontrados {len(list_of_tlsw)} semáforos.")

best_global_offsets = [0] * len(list_of_tlsw) 

custo_atual = run_simulation(best_global_offsets, list_of_tlsw)
print(f"Custo Inicial (Todos 0s): {custo_atual:.2f} segundos totais de atraso acumulado.\n")

#O Loop de execução do guloso
for idx_semaforo in range(len(list_of_tlsw)):
    nome_real = list_of_tlsw[idx_semaforo] # O nome real dos id para o sumo
    pseudo_nome = f"Semáforo_{idx_semaforo + 1}" # O nome organizado para leitura
    
    print(f"--- Otimizando {pseudo_nome} ({idx_semaforo + 1}/{len(list_of_tlsw)}) ---")
    
    melhor_custo_local = float('inf')
    melhor_offset_local = 0
    
    for offset_teste in offset_options:
        config_teste = copy.deepcopy(best_global_offsets)
        config_teste[idx_semaforo] = offset_teste
        
        if offset_teste == 0 and sum(best_global_offsets) == 0:
            custo_teste = custo_atual
        else:
            nome_unico = f"sim_{idx_semaforo}_off_{offset_teste}"
            custo_teste = run_simulation(config_teste, list_of_tlsw, nome_unico)
            
        print(f"  Testando offset {offset_teste}s -> Atraso Total: {custo_teste:.2f}s")
        
        if custo_teste < melhor_custo_local:
            melhor_custo_local = custo_teste
            melhor_offset_local = offset_teste
            
    best_global_offsets[idx_semaforo] = melhor_offset_local
    print(f"-> VENCEDOR: {pseudo_nome} travado com ajuste de {melhor_offset_local}s\n")

#Finalização e exibição dos Resultados
tempo_fim_execucao = time.time()
tempo_total_segundos = tempo_fim_execucao - tempo_inicio_execucao
minutos = int(tempo_total_segundos // 60)
segundos = int(tempo_total_segundos % 60)

print("="*50)
print("OTIMIZAÇÃO GULOSA CONCLUÍDA")
print(f"Tempo de Espera Global Reduzido para: {melhor_custo_local:.2f}s")
print(f"Tempo Total de Execução: {minutos}m {segundos}s") # Exibindo o tempo aqui!
print("Ajustes Finais de Sincronia:")

for i in range(len(list_of_tlsw)):
    pseudo_nome = f"Semáforo_{i + 1}"
    print(f"  - {pseudo_nome}: {best_global_offsets[i]}s")
print("="*50)