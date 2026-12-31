"""Privacy notice and terms, in Chinese and Spanish. A DRAFT for the test period: a lawyer has to approve it before
anybody pays. Change VERSION with every change of meaning; people agree to a version."""
import streamlit as st

VERSION = "2026-12-30-draft"
DRAFT = True

PRIVACY = ("""**我们存什么**
- 登录邮箱；密码由 Google Firebase 保管，我们看不到。
- 你填写的性别、年龄、身高、体重、目标、忌口，以及饮食、运动、体重、饮水和（如果填写）生理期、孩子的记录。
- 仅在单独启用并主动保存时，记录容器容量、产品简称和常用份量、家常菜配料用量。可在「我的 → 常用量」查看、删除或关闭并清空。偏好随备份导出，恢复时不导入。
- AI 使用次数和用量，用于控制费用。

其中身体数据和饮食记录属于健康相关的敏感信息。你可以不填，但那样就算不出每日预算。

**用来做什么**
只用于计算预算、显示记录和给出一般饮食建议。不卖数据，不投广告，不用你的记录训练模型。

**会传给谁**
- Google Firebase（数据库，圣保罗）：保存上面的数据。
- Streamlit（网页托管，美国）：运行这个 App。
- DeepSeek（中国）：只有你点 AI 按钮时才发送，且只发那一次需要的内容。估算饭菜和识别标签发送文字和照片；估算运动另发体重和性别；AI 趋势总结发送每天的热量和营养素合计；AI 讲解一周安排发送你的目标、每日预算、近 7 天平均值和菜单。不发送你的邮箱和名字。我们不保存照片，DeepSeek 如何保存请看它的隐私政策。
- Open Food Facts（法国）：只有你查条码时，才会发送条码数字。
- 开发者：其他用户看不到你的记录，但维护数据库的人技术上可以看到，只在排查问题时查看。
- 如果你授权了 Agent，它只能在授权范围内读写；有疑问的记录要你确认才计入。

**保存多久**
直到你删除或注销。登录状态最多 30 天。

**你可以**
- 随时下载全部数据：我的 → 数据备份与恢复。
- 随时修改、删除单条记录。
- 随时注销并删除全部数据：我的 → 注销账号。
- 撤回同意：停止使用并注销即可。

**未成年人**
账号仅供 18 岁以上使用。孩子的记录只能由父母或监护人填写。""",
"""**Qué guardamos**
- Tu correo. La contraseña la guarda Google Firebase; no la vemos.
- Sexo, edad, altura, peso, objetivo y restricciones, y tus registros de comidas, ejercicio, peso, agua y, si los cargás, ciclo menstrual y datos de tus hijos.
- Solo si activás la función y guardás los datos, se conservan capacidades, alias, porciones y cantidades de recetas. Podés verlas, borrarlas o desactivar y eliminar todo en Mi perfil → Cantidades habituales. Se exportan pero no se importan al restaurar.
- Cuántas consultas de IA hacés, para controlar el costo.

Los datos corporales y de alimentación son datos sensibles relacionados con la salud. Podés no darlos, pero sin ellos no se puede calcular tu meta diaria.

**Para qué**
Solo para calcular tu meta, mostrar tus registros y dar sugerencias generales. No vendemos datos, no hay publicidad y no entrenamos modelos con tus registros.

**Quién más los recibe**
- Google Firebase (base de datos, San Pablo): guarda lo anterior.
- Streamlit (alojamiento, Estados Unidos): hace funcionar la app.
- DeepSeek (China): solo cuando tocás un botón de IA y solo lo necesario para esa consulta. Para comidas y etiquetas, el texto y las fotos; para ejercicio, también tu peso y sexo; para el resumen de tendencias, los totales diarios de calorías y nutrientes; para explicar el plan semanal, tu objetivo, tu meta diaria, el promedio de 7 días y el menú. No enviamos tu correo ni tu nombre. No guardamos las fotos; DeepSeek las trata según su propia política.
- Open Food Facts (Francia): solo el número del código de barras que consultás.
- El desarrollador: ningún otro usuario ve tus registros, pero quien mantiene la base puede técnicamente acceder; solo lo hace para resolver problemas.
- Si autorizaste un Agente, accede solo a lo permitido; lo dudoso no se suma hasta que lo confirmes.

**Cuánto tiempo**
Hasta que lo borres o elimines la cuenta. La sesión dura como máximo 30 días.

**Tus derechos**
- Descargar todo: Perfil → Copia de seguridad.
- Corregir o borrar cualquier registro.
- Eliminar la cuenta y todos los datos: Perfil → Eliminar cuenta.
- Retirar el consentimiento: dejá de usar la app y eliminá la cuenta.

**Menores**
La cuenta es para mayores de 18 años. Los datos de niños solo los puede cargar su madre, padre o tutor.""")

TERMS = ("""- 这是测试版，免费使用，可能出错、中断或停止服务。重要数据请自己定期备份。
- 热量和营养值是估算，AI 会看错。保存前请核对。
- 建议只适用于一般健康成年人，不是医疗建议。怀孕、哺乳、患病、服药、有进食障碍经历，或为孩子安排饮食，请先问医生或营养师。
- 请勿上传他人隐私、违法内容，或尝试绕过访问限制。
- 营养数据来源：USDA FoodData Central（公共领域）；条码数据来自 Open Food Facts，按 ODbL 1.0 许可使用；厂商数据附原始链接。""",
"""- Es una versión de prueba gratuita: puede fallar, interrumpirse o terminar. Hacé copias de lo importante.
- Las calorías y los nutrientes son estimaciones y la IA se equivoca. Revisá antes de guardar.
- Las sugerencias son para adultos sanos y no son consejo médico. Si estás embarazada o amamantando, tenés una enfermedad, tomás medicación, tuviste un trastorno alimentario o planificás la comida de un niño, consultá antes a un profesional.
- No subas datos privados de otras personas ni contenido ilegal, ni intentes saltear los límites de acceso.
- Fuentes: USDA FoodData Central (dominio público); códigos de barras de Open Food Facts bajo licencia ODbL 1.0; datos de fabricantes con su enlace.""")


def show(tr):
    if DRAFT:
        st.caption(tr(f"内测草稿 {VERSION}，尚未经律师审定。", f"Borrador de prueba {VERSION}, sin revisión legal todavía."))
    st.markdown(tr(*PRIVACY))
    st.markdown("**" + tr("使用条款", "Condiciones de uso") + "**\n" + tr(*TERMS))


def link(tr, key):
    with st.expander(tr("隐私政策与使用条款", "Política de privacidad y condiciones"), key=key):
        show(tr)


def consent(tr):
    """A box of its own, never ticked in advance."""
    link(tr, "legal_onboarding")
    return st.checkbox(tr("我已满 18 岁，已阅读隐私政策，同意按其中所述处理我的健康相关信息，包括传送到境外服务商",
                          "Soy mayor de 18, leí la política de privacidad y acepto que se traten mis datos relacionados con la salud como se describe, incluido su envío a proveedores en el exterior"),
                       key="legal_ok")
