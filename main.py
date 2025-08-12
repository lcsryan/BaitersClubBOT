import discord
from discord.ext import commands
from discord import app_commands
import asyncio
import os
from dotenv import load_dotenv
from datetime import datetime
import motor.motor_asyncio

# ===================== CONFIGURAÇÕES =====================
load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
MONGO_URI = os.getenv("MONGO_URI")
OWNER_ID = int(os.getenv("OWNER_ID"))

LOG_CHANNEL_ID = int(1377268310630072381)
GUILD_ID = int(1362603380433879210)
SUPPORT_ROLE_ID = int(1362603380492734580)
TICKET_CATEGORY_ID = int(1388054976558927912)

intents = discord.Intents.default()
intents.members = True
intents.message_content = True 
bot = commands.Bot(command_prefix="!", intents=intents)
bot.active_tickets = {} 

try:
    cluster = motor.motor_asyncio.AsyncIOMotorClient(MONGO_URI)
    db = cluster["BaitersClubDB"]
    collection = db["verificados"]
    print("\u2705 Conectado ao MongoDB com sucesso!")
except Exception as e:
    print(f"❌ [MongoDB] Falha na conexão: {e}")
    cluster = None

async def salvar_ou_atualizar_usuario(dados):
    print(f"[MongoDB] Tentando salvar ou atualizar: {dados}")
    if not cluster:
        print("❌ [MongoDB] Conexão não inicializada.")
        return
    try:
        resultado = await collection.update_one(
            {"id": dados["id"]},
            {"$set": dados},
            upsert=True
        )
        print(f"✅ [MongoDB] Documento atualizado. Modificados: {resultado.modified_count}, Inserido: {resultado.upserted_id}")
    except Exception as e:
        print(f"❌ [MongoDB] Erro ao salvar no banco: {e}")

class VerificacaoModal(discord.ui.Modal, title="Verificação - Baiters Club"):
    nick = discord.ui.TextInput(label="Qual seu nick?", placeholder="Baiters Club", required=True)
    steam_link = discord.ui.TextInput(label="Link do seu perfil Steam", placeholder="https://steamcommunity.com/id/...", required=True)
    gc_link = discord.ui.TextInput(label="Link do seu perfil GC", placeholder="https://gamersclub.com.br/player/...", required=True)

    async def on_submit(self, interaction: discord.Interaction):
        print(f"🔔 Modal submetido por {interaction.user} ({interaction.user.id})")
        await interaction.response.defer(ephemeral=True)

        member = interaction.user
        guild = interaction.guild
        role_verificado = discord.utils.get(guild.roles, name="Verificado")

        if not role_verificado:
            print("❌ ERRO: Cargo 'Verificado' não encontrado.")
            return await interaction.followup.send("❌ Erro de configuração: cargo 'Verificado' não existe.", ephemeral=True)

        try:
            if role_verificado not in member.roles:
                await member.add_roles(role_verificado)
                print(f"✅ Cargo 'Verificado' atribuído a {member.name}")

            dados_para_db = {
                "id": str(member.id),
                "nick": str(self.nick),
                "steam": str(self.steam_link),
                "gc": str(self.gc_link),
                "timestamp": datetime.utcnow()
            }

            await salvar_ou_atualizar_usuario(dados_para_db)

            print(f"🔎 Buscando canal de log ID: {LOG_CHANNEL_ID}")
            canal_log = bot.get_channel(LOG_CHANNEL_ID)
            if canal_log:
                embed = discord.Embed(title="✅ Verificação Realizada", color=discord.Color.green(), timestamp=datetime.utcnow())
                embed.add_field(name="Usuário", value=f"{member.mention} (`{member.id}`)", inline=False)
                embed.add_field(name="Nick", value=str(self.nick), inline=True)
                embed.add_field(name="Steam", value=str(self.steam_link), inline=False)
                embed.add_field(name="GamersClub", value=str(self.gc_link), inline=False)
                await canal_log.send(embed=embed)
                print("📨 Log de verificação enviado.")
            else:
                print("⚠️ Canal de log não encontrado. Verifique o ID.")

            await interaction.followup.send("✅ Verificação concluída! Você recebeu o cargo de Verificado.", ephemeral=True)

        except discord.Forbidden:
            print("❌ Permissão insuficiente para adicionar cargo.")
            await interaction.followup.send("❌ O bot não tem permissão para atribuir o cargo 'Verificado'.", ephemeral=True)

        except Exception as e:
            print(f"❌ Erro inesperado no modal: {e}")
            await interaction.followup.send("❌ Ocorreu um erro inesperado. Contate um administrador.", ephemeral=True)

class VerificacaoView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Verificar", style=discord.ButtonStyle.green, custom_id="verificar_gc_button_persistente")
    async def verificar(self, interaction: discord.Interaction, button: discord.ui.Button):
        try:
            await interaction.response.send_modal(VerificacaoModal())
        except discord.errors.InteractionResponded:
            await interaction.followup.send("Você já iniciou este processo.", ephemeral=True)
        except Exception as e:
            print(f"❌ ERRO ao tentar enviar o modal: {e}")

@bot.tree.command(name="verificacao", description="Envia o painel de verificação neste canal.")
@app_commands.checks.has_permissions(administrator=True)
async def verificacao(interaction: discord.Interaction):
    view = VerificacaoView()
    embed = discord.Embed(
        title="✅ Seja Verificado - Baiters Club",
        description="Bem-vindo a Baiters Club! Para garantir uma melhor experiência e manter o servidor organizado, precisamos que você passe por uma verificação rápida. Clique no botão abaixo e preencha o formulário para verificar seu perfil.\n\n" 
        "Assim que for verificado, você recebera os cargos correspondentes e terá acesso completo ao servidor.\n\n"
        "Se houver algum erro, tente novamente ou chame um administrador. Basta abrir um <#1375323314888904714>.",
        color=discord.Color.from_rgb(255, 255, 0)
    )
    embed.set_image(url="https://images-ext-1.discordapp.net/external/CHgc_omwWO-Geg2MXZc-qrgKZyIhcgh7yUH7u4mvuNU/https/message.style/cdn/images/81c246d055f96e68677a35bb5cfc2a4a0edb94986c818ed171c1e9590eb9bebc.png?format=webp&quality=lossless") # Opcional: adicione um banner se quiser
    embed.set_footer(text="O processo é rápido e garante a segurança de todos.")
    await interaction.response.send_message(embed=embed, view=view)

@bot.event
async def on_ready():
    await bot.wait_until_ready()
    bot.add_view(VerificacaoView())

    print(f"🔧 Checando canal de log com ID {LOG_CHANNEL_ID}...")
    canal = bot.get_channel(LOG_CHANNEL_ID)
    if canal:
        print(f"✅ Canal de log encontrado: {canal.name}")
    else:
        print("❌ Canal de log NÃO encontrado. Verifique o ID.")

    try:
        synced = await bot.tree.sync(guild=discord.Object(id=GUILD_ID))
        print(f"✅ {len(synced)} comandos slash sincronizados com sucesso.")
    except Exception as e:
        print(f"❌ Erro ao sincronizar comandos: {e}")

    print(f'✅ Bot {bot.user} está online!')

if TOKEN and MONGO_URI:
    bot.run(TOKEN)
else:
    print("❌ ERRO CRÍTICO: Verifique se DISCORD_TOKEN e MONGO_URI estão definidos no .env")
