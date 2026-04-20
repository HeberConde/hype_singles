import os
import maya.cmds as cmds

def generate_high_quality_playblast(output_dir_override="", camera_filter_string=""):
    """
    Serviço para gerar um playblast em alta qualidade (sequência JPG offscreen).
    
    Args:
        output_dir_override (str): Parâmetro override para o local de destino.
        camera_filter_string (str): String que deve estar contida no nome da câmera selecionada.
    """
    
    # 1. Obter Nome da Cena
    scene_path = cmds.file(q=True, sceneName=True)
    if not scene_path:
        cmds.warning("A cena atual não foi salva ainda. Salvando com nome 'untitled_scene'.")
        scene_name = "untitled_scene"
    else:
        scene_name = os.path.splitext(os.path.basename(scene_path))[0]

    # 2. Local de Destino: Parameter Override + Subfolder (nome da cena)
    if not output_dir_override:
        # Se não for fornecido um override, tenta salvar na pasta images do projeto
        workspace = cmds.workspace(q=True, rootDirectory=True)
        images_dir = cmds.workspace(fileRuleEntry='images')
        output_dir_override = os.path.join(workspace, images_dir)
        
    # Subfolder com o nome da cena
    target_dir = os.path.join(output_dir_override, scene_name)
    
    if not os.path.exists(target_dir):
        try:
            os.makedirs(target_dir)
        except Exception as e:
            cmds.error(f"Erro ao criar diretório {target_dir}: {str(e)}")
            return
            
    # Arquivo base para sequência de imagens.
    # O Maya adicionará a extensão (JPG) e o número do frame automaticamente.
    output_base_path = os.path.join(target_dir, scene_name)
    
    # 3. Parâmetro de Câmera 
    # Encontra a câmera que contém a string (procurando no transform pai)
    target_camera = None
    if camera_filter_string:
        cameras = cmds.ls(type='camera')
        for cam in cameras:
            # Pega o transform (ex: 'render_cam' pai de 'render_camShape')
            cam_transform = cmds.listRelatives(cam, parent=True, fullPath=True)
            if cam_transform:
                cam_name = cam_transform[0].split('|')[-1]
                if camera_filter_string in cam_name or camera_filter_string in cam:
                    target_camera = cam_transform[0]
                    break
                    
        if not target_camera:
            cmds.warning(f"Nenhuma câmera encontrada contendo a string: '{camera_filter_string}'.")
            return
            
    # 4. Range da Cena (usando Default Render Globals)
    start_frame = cmds.getAttr("defaultRenderGlobals.startFrame")
    end_frame = cmds.getAttr("defaultRenderGlobals.endFrame")
    
    # 5. Resolução de Render
    width = cmds.getAttr("defaultResolution.width")
    height = cmds.getAttr("defaultResolution.height")
    
    print("=" * 40)
    print("PLAYBLAST SERVICE")
    print(f"Cena       : {scene_name}")
    print(f"Câmera     : {target_camera if target_camera else 'Viewport Atual'}")
    print(f"Directory  : {target_dir}")
    print(f"Resolução  : {width} x {height}")
    print(f"Time Range : {start_frame} to {end_frame}")
    print("=" * 40)
    
    # 6. Preparando Viewport se a câmera for selecionada
    # Uma vez que queremos offScreen, podemos forçar a visualização em um ModelPanel existente
    if target_camera:
        panels = cmds.getPanel(type='modelPanel')
        if panels:
            active_panel = panels[0]
            for p in panels:
                if cmds.modelPanel(p, q=True, modelEditor=True):
                    active_panel = p
                    break
            
            # Switch view to requested camera
            cmds.lookThru(target_camera, active_panel)
            
            # Force high quality shaded display options
            cmds.modelEditor(active_panel, edit=True, 
                             displayAppearance='smoothShaded',
                             displayTextures=True,
                             highResolution=True)
            
    # 7. Render Offscreen em Alta Qualidade (Sequência JPG)
    try:
        # Fazer Render offScreen com os parâmetros requeridos.
        # sequenceTime e clearCache ajudam na estabilidade, percent a 100 define HQ
        result = cmds.playblast(
            filename=output_base_path,
            format="image",
            compression="jpg",
            quality=100,
            percent=100,
            widthHeight=[width, height],
            startTime=start_frame,
            endTime=end_frame,
            offScreen=True,         # Offscreen Render
            viewer=False,           # Sem abrir player automático
            showOrnaments=False,    # Sem overlay HUD do maya
            forceOverwrite=True,
            clearCache=True
        )
        print(f"▶ Playblast gerado com sucesso em: {result}")
        return result
    except Exception as e:
        cmds.error(f"Erro ao gerar playblast: {str(e)}")


def build_ui():
    """ Constrói uma janela de interface padrão do Maya para o serviço """
    win_name = "playblastServiceUI"
    if cmds.window(win_name, exists=True):
        cmds.deleteUI(win_name)

    cmds.window(win_name, title="Playblast Service [HQ]", widthHeight=(450, 250), sizeable=True)
    # Background options and layouts
    cmds.columnLayout(adjustableColumn=True, rowSpacing=10, columnAttach=('both', 15))

    cmds.separator(h=15, style='none')
    cmds.text(label="PLAYBLAST SERVICE", font="boldLabelFont", align="center")
    cmds.separator(h=10)

    # Parametro de Câmera
    cmds.text(label="Parâmetro: String Contida no Nome da Câmera", align="left")
    cam_str_field = cmds.textField(text="")

    cmds.separator(h=5, style='none')

    # Parametro de Destino
    cmds.text(label="Parâmetro Override: Local de Destino", align="left")
    cmds.rowLayout(numberOfColumns=2, adjustableColumn=1)
    dir_override_field = cmds.textField(text="")
    def choose_folder(*args):
        folder = cmds.fileDialog2(dialogStyle=2, fileMode=2, caption="Selecione o diretório Output Override")
        if folder:
            cmds.textField(dir_override_field, e=True, text=folder[0])
    cmds.button(label="Selecionar", command=choose_folder, width=80)
    cmds.setParent("..")

    cmds.separator(h=15)

    # Botão de Execução
    def on_execute(*args):
        cam_val = cmds.textField(cam_str_field, q=True, text=True)
        dir_val = cmds.textField(dir_override_field, q=True, text=True)
        
        # Validations before logic
        if not cam_val:
            cmds.warning("Aviso: Nenhuma string de câmera informada. Utilizará câmera ativa.")
            
        cmds.button(execute_btn, edit=True, label="Processando...", enable=False)
        # Executa o serviço
        generate_high_quality_playblast(output_dir_override=dir_val, camera_filter_string=cam_val)
        cmds.button(execute_btn, edit=True, label="GERAR PLAYBLAST", enable=True)

    execute_btn = cmds.button(label="GERAR PLAYBLAST", height=50, backgroundColor=(0.2, 0.5, 0.2), command=on_execute)
    
    cmds.separator(h=10, style='none')

    cmds.showWindow(win_name)

if __name__ == "__main__":
    # Remove aspas caso queira chamar a UI ao rodar este arquivo diretamente
    # build_ui()
    pass
