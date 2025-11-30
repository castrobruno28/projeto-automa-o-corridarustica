"""
Sistema de Inscrição para Corrida Rústica - Versão 2.5 (Robusta)
Autor: Bruno Castro
Data: 2025
"""

import json
import os
import re
import tempfile
import traceback
from datetime import datetime, date
from pathlib import Path
from typing import Dict, List, Tuple, Optional


# -------------------------
# Helpers de caminho/gravação
# -------------------------
def escolher_caminho_gravavel(nome_arquivo: str) -> Path:
    """
    Tenta encontrar um caminho gravável na ordem:
    1) diretório atual
    2) diretório home do usuário
    3) diretório temporário do sistema
    Retorna Path (sempre).
    """
    candidatos = [
        Path.cwd() / nome_arquivo,
        Path.home() / nome_arquivo,
        Path(tempfile.gettempdir()) / nome_arquivo,
    ]
    last_exc = None
    for p in candidatos:
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            # tenta abrir em append para testar permissão
            with open(p, "a", encoding="utf-8"):
                pass
            return p
        except Exception as e:
            last_exc = e
            continue
    # se chegou aqui, retorna o temp mesmo assim
    fallback = Path(tempfile.gettempdir()) / nome_arquivo
    print(f"Atenção: não foi possível garantir gravação nos locais usuais. Usando fallback: {fallback}")
    if last_exc:
        print(f"Última exceção de teste: {repr(last_exc)}")
    return fallback


# -------------------------
# Validações
# -------------------------
class ValidadorDados:
    @staticmethod
    def validar_nome(nome: str) -> bool:
        if not nome or len(nome.strip()) < 3:
            return False
        return bool(re.fullmatch(r"[A-Za-zÀ-ÿ\s]+", nome.strip()))

    @staticmethod
    def validar_cpf(cpf: str) -> bool:
        cpf_numeros = re.sub(r"\D", "", str(cpf))
        if len(cpf_numeros) != 11:
            return False
        if cpf_numeros == cpf_numeros[0] * 11:
            return False

        def calcular_digito(cpf_part: str) -> str:
            soma = 0
            peso = len(cpf_part) + 1
            for ch in cpf_part:
                soma += int(ch) * peso
                peso -= 1
            resto = soma % 11
            return "0" if resto < 2 else str(11 - resto)

        dig1 = calcular_digito(cpf_numeros[:9])
        dig2 = calcular_digito(cpf_numeros[:9] + dig1)
        return cpf_numeros[-2:] == dig1 + dig2

    @staticmethod
    def validar_email(email: str) -> bool:
        padrao = r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}"
        return bool(re.fullmatch(padrao, email.strip()))

    @staticmethod
    def validar_telefone(telefone: str) -> bool:
        numeros = re.sub(r"\D", "", str(telefone))
        return len(numeros) >= 10

    @staticmethod
    def validar_data_nascimento(data: str) -> bool:
        try:
            datetime.strptime(data, "%d/%m/%Y")
            return True
        except Exception:
            return False


# -------------------------
# Gerador de números com fallback robusto
# -------------------------
class GeradorNumeros:
    def __init__(self, arquivo_controle: str = "dados/controle_numeros.json"):
        # calcula caminho gravável definitivo
        self.arquivo_controle_path: Path = escolher_caminho_gravavel(arquivo_controle)
        print(f"[GeradorNumeros] Arquivo de controle usado: {self.arquivo_controle_path}")
        self.ultimo_numero: int = 0
        self._carregar_ultimo_numero()

    def _carregar_ultimo_numero(self):
        try:
            if self.arquivo_controle_path.exists():
                with open(self.arquivo_controle_path, "r", encoding="utf-8") as f:
                    dados = json.load(f)
                    self.ultimo_numero = int(dados.get("ultimo_numero", 0))
            else:
                # inicializa arquivo com 0
                self._salvar_ultimo_numero()
        except PermissionError as e:
            print(f"[GeradorNumeros] Sem permissão para ler '{self.arquivo_controle_path}'. Usando numeração em memória. ({e})")
            self.ultimo_numero = 0
        except Exception as e:
            print(f"[GeradorNumeros] Erro ao carregar numeração: {e}")
            self.ultimo_numero = 0

    def _salvar_ultimo_numero(self):
        try:
            with open(self.arquivo_controle_path, "w", encoding="utf-8") as f:
                json.dump({"ultimo_numero": int(self.ultimo_numero)}, f, ensure_ascii=False, indent=2)
        except PermissionError as e:
            print(f"[GeradorNumeros] Permissão negada ao salvar '{self.arquivo_controle_path}': {e}. Numeração permanecerá em memória.")
        except Exception as e:
            print(f"[GeradorNumeros] Erro ao salvar numeração: {e}")

    def gerar_proximo_numero(self) -> int:
        self.ultimo_numero += 1
        self._salvar_ultimo_numero()
        return self.ultimo_numero

    def resetar_numeracao(self):
        self.ultimo_numero = 0
        self._salvar_ultimo_numero()


# -------------------------
# Armazenamento com fallback robusto
# -------------------------
class ArmazenamentoDados:
    def __init__(self, arquivo: str = "dados/inscricoes_corrida.json"):
        self.arquivo_path: Path = escolher_caminho_gravavel(arquivo)
        print(f"[ArmazenamentoDados] Arquivo de inscrições usado: {self.arquivo_path}")
        self.inscricoes: List[Dict] = self._carregar_inscricoes()

    def _carregar_inscricoes(self) -> List[Dict]:
        try:
            if self.arquivo_path.exists():
                with open(self.arquivo_path, "r", encoding="utf-8") as f:
                    dados = json.load(f)
                    # aceita lista ou dict
                    if isinstance(dados, list):
                        return dados
                    if isinstance(dados, dict) and "inscricoes" in dados and isinstance(dados["inscricoes"], list):
                        return dados["inscricoes"]
                    if isinstance(dados, dict):
                        return [dados]
            return []
        except PermissionError as e:
            print(f"[ArmazenamentoDados] Sem permissão para ler '{self.arquivo_path}': {e}. Iniciando em memória.")
            return []
        except json.JSONDecodeError:
            print(f"[ArmazenamentoDados] Arquivo '{self.arquivo_path}' corrompido. Iniciando lista vazia.")
            return []
        except Exception as e:
            print(f"[ArmazenamentoDados] Erro ao carregar inscrições: {e}")
            return []

    def salvar_inscricoes(self):
        try:
            with open(self.arquivo_path, "w", encoding="utf-8") as f:
                json.dump(self.inscricoes, f, ensure_ascii=False, indent=2)
        except PermissionError as e:
            print(f"[ArmazenamentoDados] Permissão negada ao salvar '{self.arquivo_path}': {e}. Alterações ficarão em memória.")
        except Exception as e:
            print(f"[ArmazenamentoDados] Erro ao salvar inscrições: {e}")

    def adicionar_inscricao(self, atleta):
        try:
            registro = atleta.to_dict() if hasattr(atleta, "to_dict") else dict(atleta)
            self.inscricoes.append(registro)
            self.salvar_inscricoes()
        except Exception as e:
            print(f"[ArmazenamentoDados] Erro ao adicionar inscrição: {e}")
            traceback.print_exc()

    def buscar_por_cpf(self, cpf: str) -> Optional[Dict]:
        cpf_limpo = re.sub(r"\D", "", str(cpf))
        for inscr in self.inscricoes:
            if re.sub(r"\D", "", str(inscr.get("cpf", ""))) == cpf_limpo:
                return inscr
        return None

    def buscar_por_numero_peito(self, numero: int) -> Optional[Dict]:
        for inscr in self.inscricoes:
            try:
                if int(inscr.get("numero_peito", -1)) == int(numero):
                    return inscr
            except Exception:
                continue
        return None

    def atualizar_inscricao(self, cpf: str, novos_dados: dict) -> bool:
        cpf_limpo = re.sub(r"\D", "", str(cpf))
        for i, inscr in enumerate(self.inscricoes):
            if re.sub(r"\D", "", str(inscr.get("cpf", ""))) == cpf_limpo:
                # normaliza
                if "idade" in novos_dados:
                    try:
                        novos_dados["idade"] = int(novos_dados["idade"])
                    except Exception:
                        novos_dados["idade"] = inscr.get("idade", 0)
                if "numero_peito" in novos_dados:
                    try:
                        novos_dados["numero_peito"] = int(novos_dados["numero_peito"])
                    except Exception:
                        novos_dados["numero_peito"] = inscr.get("numero_peito", 0)
                self.inscricoes[i].update(novos_dados)
                self.salvar_inscricoes()
                return True
        return False

    def remover_inscricao(self, cpf: str) -> bool:
        cpf_limpo = re.sub(r"\D", "", str(cpf))
        for i, inscr in enumerate(self.inscricoes):
            if re.sub(r"\D", "", str(inscr.get("cpf", ""))) == cpf_limpo:
                self.inscricoes.pop(i)
                self.salvar_inscricoes()
                return True
        return False

    def obter_todas_inscricoes(self) -> List[Dict]:
        return self.inscricoes

    def obter_estatisticas(self) -> Dict:
        total = len(self.inscricoes)
        if total == 0:
            return {"total": 0}
        por_distancia = {}
        por_sexo = {}
        for inscr in self.inscricoes:
            dist = inscr.get("distancia", "Não informado")
            sexo = inscr.get("sexo", "N")
            por_distancia[dist] = por_distancia.get(dist, 0) + 1
            por_sexo[sexo] = por_sexo.get(sexo, 0) + 1
        return {"total": total, "por_distancia": por_distancia, "por_sexo": por_sexo}


# -------------------------
# Atleta
# -------------------------
class Atleta:
    def __init__(self, nome: str, cpf: str, email: str, telefone: str,
                 data_nascimento: str, idade: int, sexo: str, distancia: str, numero_peito: int):
        self.nome = nome
        self.cpf = cpf
        self.email = email
        self.telefone = telefone
        self.data_nascimento = data_nascimento
        self.idade = int(idade)
        self.sexo = sexo
        self.distancia = distancia
        self.numero_peito = int(numero_peito)
        self.data_inscricao = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

    def to_dict(self) -> Dict:
        return {
            "nome": self.nome,
            "cpf": self.cpf,
            "email": self.email,
            "telefone": self.telefone,
            "data_nascimento": self.data_nascimento,
            "idade": self.idade,
            "sexo": self.sexo,
            "distancia": self.distancia,
            "numero_peito": self.numero_peito,
            "data_inscricao": self.data_inscricao,
        }


# -------------------------
# Sistema principal
# -------------------------
class SistemaInscricao:
    def __init__(self):
        self.validador = ValidadorDados()
        self.gerador_numeros = GeradorNumeros()
        self.armazenamento = ArmazenamentoDados()
        self.distancias = {"1": "3 km - Caminhada", "2": "5 km - Corrida", "3": "10 km - Corrida"}

    def exibir_menu(self):
        print("\n" + "=" * 50)
        print("    SISTEMA DE INSCRIÇÃO - CORRIDA RÚSTICA")
        print("=" * 50)
        print("1. Realizar nova inscrição")
        print("2. Ver todas as inscrições")
        print("3. Buscar inscrição (CPF ou nº peito)")
        print("4. Alterar inscrição (CPF)")
        print("5. Cancelar inscrição (CPF)")
        print("6. Gerar relatório (txt)")
        print("7. Ver estatísticas")
        print("8. Sair")
        print("=" * 50)

    def obter_data_nascimento(self) -> Tuple[str, int]:
        while True:
            data_str = input("Data de nascimento (DD/MM/AAAA): ").strip()
            if not self.validador.validar_data_nascimento(data_str):
                print("Data inválida. Use DD/MM/AAAA.")
                continue
            dt = datetime.strptime(data_str, "%d/%m/%Y").date()
            hoje = date.today()
            idade = hoje.year - dt.year - ((hoje.month, hoje.day) < (dt.month, dt.day))
            if not (10 <= idade <= 100):
                print("Idade calculada fora do intervalo (10-100). Verifique.")
                continue
            print(f"Idade calculada automaticamente: {idade} anos")
            return data_str, idade

    def escolher_distancia(self) -> Optional[str]:
        print("\n--- ESCOLHA A DISTÂNCIA ---")
        for k, v in self.distancias.items():
            print(f"{k}. {v}")
        tent = 0
        while tent < 3:
            escolha = re.sub(r"\D", "", input("Digite a opção (1-3): ").strip())
            if escolha in self.distancias:
                return self.distancias[escolha]
            tent += 1
            print(f"Opção inválida ({tent}/3).")
        print("Tentativas esgotadas.")
        return None

    def coletar_dados_atleta(self) -> Optional[Atleta]:
        try:
            nome = input("Nome completo: ").strip()
            if not self.validador.validar_nome(nome):
                print("Nome inválido.")
                return None

            cpf = input("CPF (somente números): ").strip()
            if not self.validador.validar_cpf(cpf):
                print("CPF inválido.")
                return None
            if self.armazenamento.buscar_por_cpf(cpf):
                print("CPF já cadastrado.")
                return None

            email = input("E-mail: ").strip()
            if not self.validador.validar_email(email):
                print("E-mail inválido.")
                return None

            telefone = input("Telefone (com DDD): ").strip()
            if not self.validador.validar_telefone(telefone):
                print("Telefone inválido.")
                return None

            data_nasc, idade = self.obter_data_nascimento()

            sexo = input("Sexo (M/F): ").strip().upper()
            if sexo not in ("M", "F"):
                print("Sexo inválido.")
                return None

            distancia = self.escolher_distancia()
            if not distancia:
                return None

            numero_peito = self.gerador_numeros.gerar_proximo_numero()

            return Atleta(nome, cpf, email, telefone, data_nasc, idade, sexo, distancia, numero_peito)
        except KeyboardInterrupt:
            print("\nCadastro cancelado.")
            return None
        except Exception as e:
            print(f"Erro inesperado ao coletar dados: {e}")
            traceback.print_exc()
            return None

    def nova_inscricao(self):
        atleta = self.coletar_dados_atleta()
        if not atleta:
            print("Inscrição abortada.")
            return
        self.armazenamento.adicionar_inscricao(atleta)
        print("\n🎉 Inscrição concluída com sucesso!")
        print("Obrigado por participar! 🏃‍♂️💨")
        print(f"Nº Peito: {atleta.numero_peito:04d} | Distância: {atleta.distancia}")

    def ver_todas_inscricoes(self):
        inscricoes = self.armazenamento.obter_todas_inscricoes()
        if not inscricoes:
            print("Nenhuma inscrição registrada.")
            return
        for i, insc in enumerate(inscricoes, 1):
            print(f"\n--- Inscrição {i} ---")
            print(f"Nº Peito: {int(insc.get('numero_peito',0)):04d}")
            print(f"Nome: {insc.get('nome','')}")
            print(f"CPF: {insc.get('cpf','')}")
            print(f"Idade: {insc.get('idade',0)}")
            print(f"Distância: {insc.get('distancia','')}")
            print(f"Data inscrição: {insc.get('data_inscricao','')}")

    def buscar_inscricao(self):
        op = input("Buscar por (1) CPF ou (2) Nº peito? ").strip()
        if op == "1":
            cpf = input("CPF: ").strip()
            res = self.armazenamento.buscar_por_cpf(cpf)
        elif op == "2":
            try:
                num = int(input("Nº peito: ").strip())
            except ValueError:
                print("Número inválido.")
                return
            res = self.armazenamento.buscar_por_numero_peito(num)
        else:
            print("Opção inválida.")
            return
        if res:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print("Não encontrado.")

    def alterar_inscricao(self):
        cpf = input("Digite o CPF da inscrição a alterar: ").strip()
        if not self.armazenamento.buscar_por_cpf(cpf):
            print("CPF não encontrado.")
            return
        print("1. E-mail\n2. Telefone\n3. Distância")
        op = input("Escolha: ").strip()
        novos = {}
        if op == "1":
            novo = input("Novo e-mail: ").strip()
            if not self.validador.validar_email(novo):
                print("E-mail inválido.")
                return
            novos["email"] = novo
        elif op == "2":
            novo = input("Novo telefone: ").strip()
            if not self.validador.validar_telefone(novo):
                print("Telefone inválido.")
                return
            novos["telefone"] = novo
        elif op == "3":
            dist = self.escolher_distancia()
            if not dist:
                return
            novos["distancia"] = dist
        else:
            print("Opção inválida.")
            return
        if self.armazenamento.atualizar_inscricao(cpf, novos):
            print("Atualização realizada.")
        else:
            print("Erro ao atualizar.")

    def cancelar_inscricao(self):
        cpf = input("Digite o CPF da inscrição a cancelar: ").strip()
        if self.armazenamento.remover_inscricao(cpf):
            print("Inscrição removida.")
        else:
            print("Não encontrada ou erro.")

    def gerar_relatorio(self, tracebox=None):
        inscricoes = self.armazenamento.obter_todas_inscricoes()
        if not inscricoes:
            print("Nada para relatar.")
            return
        arquivo = escolher_caminho_gravavel("dados/relatorio_inscricoes.txt")
        try:
            with open(arquivo, "w", encoding="utf-8") as f:
                f.write("RELATÓRIO DE INSCRIÇÕES\n")
                f.write(f"Gerado em: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n\n")
                for i, insc in enumerate(inscricoes, 1):
                    f.write(f"--- Inscrição {i} ---\n")
                    f.write(json.dumps(insc, ensure_ascii=False, indent=2) + "\n\n")
            print(f"Relatório salvo em: {arquivo}")
        except PermissionError:
            print(f"Permissão negada para criar '{arquivo}'. Relatório não foi salvo.")
        except Exception as e:
            print(f"Erro ao gerar relatório: {e}")
            tracebox.print_exc()

    def ver_estatisticas(self):
        stats = self.armazenamento.obter_estatisticas()
        if stats.get("total", 0) == 0:
            print("Nenhuma inscrição.")
            return
        print(f"Total: {stats['total']}")
        print("Por distância:")
        for d, q in stats["por_distancia"].items():
            print(f" - {d}: {q}")
        print("Por sexo:")
        for s, q in stats["por_sexo"].items():
            print(f" - {s}: {q}")

    def executar(self):
        while True:
            try:
                self.exibir_menu()
                opc = input("Opção: ").strip()
                if opc == "1":
                    self.nova_inscricao()
                elif opc == "2":
                    self.ver_todas_inscricoes()
                elif opc == "3":
                    self.buscar_inscricao()
                elif opc == "4":
                    self.alterar_inscricao()
                elif opc == "5":
                    self.cancelar_inscricao()
                elif opc == "6":
                    self.gerar_relatorio()
                elif opc == "7":
                    self.ver_estatisticas()
                elif opc == "8":
                    print("Saindo... Até mais! 🏁")
                    break
                else:
                    print("Opção inválida.")
            except KeyboardInterrupt:
                print("\nEncerrando por teclado.")
                break
            except Exception as e:
                print(f"Erro inesperado: {e}")
                traceback.print_exc()


# -------------------------
# Run
# -------------------------
if __name__ == "__main__":
    sistema = SistemaInscricao()
    sistema.executar()