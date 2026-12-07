"""
- HDpip: A pip GUI based on maliang
- Copyright © 2025 寒冬利刃.
- License: GPL-3

本文件是主文件。
"""

from typing import *
import pathlib
import queue
import threading
import tkinter
import webbrowser

if __name__ == "__main__" and __package__ is None:
    import sys
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
    __package__ = "HDpip.gui"

from typing_extensions import override
from packaging.utils import canonicalize_name

import maliang.core.configs
import maliang.core.virtual
import maliang.table
import maliang.theme

base_dir = pathlib.Path(__file__).parents[1].resolve()

from .. import core

from . import custom
from .custom.util import ss
from .custom.media import bi

class AboutCanvas(custom.containers.Canvas):
    """
    关于画布。
    """

    @override
    def renderLanguage(self) -> None:
        """
        渲染语言。
        """

        self.title.set(self.data_manager.language["program_name"] + "(" + self.data_manager.language["program_subname"] + ")")
        self.description.set(self.data_manager.language["main", "description"])

    @override
    def __init__(self, master: maliang.Canvas | maliang.core.virtual.Widget | maliang.Tk | maliang.Toplevel, data_manager: core.data.DataManager = core.data.data_manager):
        """
        :param master: 父控件
        :type master: maliang.Canvas | maliang.core.virtual.Widget | maliang.Tk | maliang.Toplevel
        :param data_manager: 数据管理器
        :type data_manager: core.data.DataManager
        """

        super().__init__(master, expand = "xy", auto_zoom = True, auto_update = True, data_manager = data_manager)

        self.image = maliang.Image(self, ss((25, 25)), ss((50, 50)), image = self.winfo_toplevel().icon_)
        self.title = maliang.Text(self, ss((100, 25)), None, anchor = "w", fontsize = ss(32))
        self.version = maliang.Text(self, ss((100, 75)), None, anchor = "w", fontsize = ss(30), text = core.system.getVersion())
        self.version.style.set(fg = custom.color.primary)
        self.description = maliang.Text(self, ss((25, 125)), None, anchor = "w", fontsize = ss(25))

        self.renderLanguage()

class ControlCanvas(custom.containers.Canvas):
    """
    控制画布。
    """

    @override
    def renderLanguage(self) -> None:
        """
        渲染语言。
        """

        self.install_button.set(self.data_manager.language["main", "install_button"])
        self.uninstall_button.set(self.data_manager.language["main", "uninstall_button"])
        self.upgrade_button.set(self.data_manager.language["main", "upgrade_button"])
        self.setting_button.set(self.data_manager.language["main", "setting_button"])

    @override
    def __init__(self, master: maliang.Canvas | maliang.core.virtual.Widget | maliang.Tk | maliang.Toplevel, data_manager: core.data.DataManager = core.data.data_manager):
        """
        :param master: 父控件
        :type master: maliang.Canvas | maliang.core.virtual.Widget | maliang.Tk | maliang.Toplevel
        :param data_manager: 数据管理器
        :type data_manager: core.data.DataManager
        """

        super().__init__(master, expand = "xy", auto_zoom = True, auto_update = True, data_manager = data_manager)

        self.install_button = custom.widgets.Button(self, ss((40, 40)), ss((120, 60)), theme = "outline-success", icon = bi("box-seam"), fontsize = ss(30))
        self.uninstall_button = custom.widgets.Button(self, ss((190, 40)), ss((120, 60)), theme = "outline-danger", icon = bi("trash"), fontsize = ss(30))
        self.upgrade_button = custom.widgets.Button(self, ss((40, 140)), ss((120, 60)), theme = "outline-primary", icon = bi("arrow-up"), fontsize = ss(30))
        self.setting_button = custom.widgets.Button(self, ss((190, 140)), ss((120, 60)), theme = "outline-secondary", icon = bi("gear"), fontsize = ss(30))

        self.renderLanguage()

class MirrorCanvas(custom.containers.Canvas):
    """
    镜像画布。
    """

    @override
    def renderLanguage(self) -> None:
        """
        渲染语言。
        """

        self.title.set(self.data_manager.language["main", "mirror"])
        self.switch_button.set(self.data_manager.language["main", "switch_button"])
        self.auto_switch_button.set(self.data_manager.language["main", "auto_switch_button"])
        self.view_button.set(self.data_manager.language["main", "view_button"])
        self.copy_button.set(self.data_manager.language["main", "copy_button"])
        self.copy_pip_button.set(self.data_manager.language["main", "copy_pip_button"])

    @override
    def __init__(self, master: maliang.Canvas | maliang.core.virtual.Widget | maliang.Tk | maliang.Toplevel, data_manager: core.data.DataManager = core.data.data_manager):
        """
        :param master: 父控件
        :type master: maliang.Canvas | maliang.core.virtual.Widget | maliang.Tk | maliang.Toplevel
        :param data_manager: 数据管理器
        :type data_manager: core.data.DataManager
        """

        super().__init__(master, expand = "xy", auto_zoom = True, auto_update = True, data_manager = data_manager)

        self.create_rectangle(ss((0, 0, 350, 50)), fill = custom.color.primary, outline = "")
        self.title = maliang.Text(self, ss((10, 0)), None, anchor = "nw", fontsize = ss(30))
        self.title.style.set(fg = custom.color.white)
        self.switch_button = custom.widgets.Button(self, ss((340, 25)), ss((80, 30)), anchor = "e", theme = "outline-light", icon = bi("toggles"), fontsize = ss(20))
        self.auto_switch_button = custom.widgets.Button(self, ss((250, 25)), ss((120, 30)), anchor = "e", theme = "outline-light", icon = bi("arrow-repeat"), fontsize = ss(20))

        self.text = maliang.Text(self, ss((20, 65)), None, fontsize = ss(20))
        self.view_button = custom.widgets.Button(self, ss((250, 65)), ss((80, 30)), theme = "outline-default", icon = bi("eye"), fontsize = ss(20))
        self.copy_button = custom.widgets.Button(self, ss((20, 110)), ss((80, 30)), theme = "outline-primary", icon = bi("clipboard"), fontsize = ss(20))
        self.copy_pip_button = custom.widgets.Button(self, ss((130, 110)), ss((200, 30)), theme = "primary", icon = bi("clipboard-data"), fontsize = ss(20))

        self.renderLanguage()

class LinkCanvas(custom.containers.Canvas):
    """
    链接画布。
    """

    @override
    def renderLanguage(self) -> None:
        self.title.set(self.data_manager.language["main", "useful_link"])
        self.tip.set(self.data_manager.language["main", "link_tip"])

    def _openLink(self, event: tkinter.Event) -> None:
        """
        双击链接时打开链接。

        :param event: 事件
        :type event: tkinter.Event
        """

        row = self.table.MT.identify_row(event = event, allow_end = False)
        if row is None:
            return
        url = self.table.get_cell_data(row, 1)
        if isinstance(url, str) and url.startswith(("http://", "https://")):
            webbrowser.open_new_tab(url)

    @override
    def __init__(self, master: maliang.Canvas | maliang.core.virtual.Widget | maliang.Tk | maliang.Toplevel, data_manager: core.data.DataManager = core.data.data_manager):
        """
        :param master: 父控件
        :type master: maliang.Canvas | maliang.core.virtual.Widget | maliang.Tk | maliang.Toplevel
        :param data_manager: 数据管理器
        :type data_manager: core.data.DataManager
        """

        super().__init__(master, expand = "xy", auto_zoom = True, auto_update = True, data_manager = data_manager)

        self.create_rectangle(ss((0, 0, 350, 50)), fill = custom.color.primary, outline = "")
        self.title = maliang.Text(self, ss((10, 0)), None, anchor = "nw", fontsize = ss(30))
        self.title.style.set(fg = custom.color.white)
        self.tip = maliang.Text(self, ss((340, 25)), None, anchor = "e", fontsize = ss(20), justify = "right")
        self.tip.style.set(fg = custom.color.white)
        self.table = custom.widgets.HorizontallyFixedTable(
            self, 
            data = [
                ["Python", "https://www.python.org/"], 
                ["PyPI", "https://pypi.org/"], 
                ["GitHub", "https://github.com/"], 
                ["VSCode", "https://code.visualstudio.com/"], 
            ], 
            header = ["item", "value"], 
            total_rows = 4, 
            total_columns = 2, 
            show_header = False, 
            show_row_index = False, 
            show_vertical_grid = True, 
            show_horizontal_grid = True, 
        )
        self.table.place(x = 0, y = ss(50), width = ss(348), height = ss(250))
        self.after_idle(lambda: (
            self.table.set_column_widths([ss(100), ss(348) - ss(100)]),
        ))
        self.table.MT.bind("<Double-Button-1>", self._openLink, add = "+")

        self.renderLanguage()

class ListCanvas(custom.containers.Canvas):
    """当前 Python 环境的软件包列表。"""

    @override
    def renderLanguage(self, ) -> None:
        """更新文案，保留搜索、筛选和勾选状态。"""

        self.list_language = self.default_list_language | self.data_manager.language["main"].get("package_list", {})
        language = self.list_language
        self.title.set(language["title"])
        self.search_button.set(language["search"])
        self.table.set_header_data(language["headers"][1:], c = (1, 2, 3))
        if self.filter_option is not None:
            self.filter_option.destroy()
        filters = tuple(language["filters"])
        if len(filters) == 3:
            filters += (self.default_list_language["filters"][3],)
        self.filter_option = maliang.OptionButton(self, ss((10, 110)), ss((330, 35)), text = filters, fontsize = ss(18), default = self.filter_index, command = self.filterPackages, align = "down")
        self._renderPackages()

    @override
    def onLanguageChange(self, event_type: str, event_data: dict[str, Any], ) -> None:
        if event_type == "load":
            self.renderLanguage()

    @override
    def destroy(self, ) -> None:
        """停止 Tk 轮询，后台读取结束后不再访问窗口。"""

        if self.poll_id is not None:
            self.after_cancel(self.poll_id)
            self.poll_id = None
        if self.outdated_poll_id is not None:
            self.after_cancel(self.outdated_poll_id)
            self.outdated_poll_id = None
        maliang.theme.remove_event(self.table.theme)
        if self.table.after_redraw_id is not None:
            self.table.after_cancel(self.table.after_redraw_id)
            self.table.after_redraw_id = None
        super().destroy()

    @override
    def __init__(
        self,
        master: maliang.Canvas | maliang.core.virtual.Widget | maliang.Tk | maliang.Toplevel,
        data_manager: core.data.DataManager = core.data.data_manager,
    ) -> None:
        super().__init__(master, expand = "xy", auto_zoom = True, auto_update = True, data_manager = data_manager, width = ss(350), height = ss(800))
        self.packages: list[dict[str, str]] = []
        self.visible_packages: list[dict[str, str]] = []
        self.selected_packages: set[str] = set()
        self.filter_index = 0
        self.filter_option = None
        self.loading = False
        self.load_failed = False
        self.poll_id = None
        self.results: queue.Queue = queue.Queue()
        self.outdated_packages: set[str] | None = None
        self.outdated_loading = False
        self.outdated_failed = False
        self.outdated_poll_id = None
        self.outdated_results: queue.Queue = queue.Queue()
        self.package_revision = 0
        default_language = core.data.Data()
        default_language.open(self.data_manager.default_language_dir / "en.json")
        default_language.load()
        self.default_list_language = default_language["main", "package_list"]

        self.create_rectangle(ss((0, 0, 350, 50)), fill = custom.color.primary, outline = "")
        self.title = maliang.Text(self, ss((10, 0)), None, anchor = "nw", fontsize = ss(30))
        self.title.style.set(fg = custom.color.white)
        self.refresh_button = custom.widgets.Button(self, ss((340, 25)), ss((35, 30)), anchor = "e", theme = "outline-light", icon = bi("arrow-repeat"), fontsize = ss(20), command = self.refreshPackages)
        self.search_input = maliang.InputBox(self, ss((10, 65)), ss((235, 35)), fontsize = ss(18))
        self.search_input.bind("<KeyRelease>", lambda event: self.searchPackages() if self.search_input.state == "active" else None, auto_detect = False)
        self.search_button = custom.widgets.Button(self, ss((255, 65)), ss((85, 35)), theme = "outline-primary", fontsize = ss(18), command = self.searchPackages)
        self.letter_buttons = {}
        for index, letter in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ#"):
            button = custom.widgets.Button(self, ss((10 + index % 9 * 37, 160 + index // 9 * 33)), ss((34, 28)), text = letter, fontsize = ss(17), theme = "outline-secondary", command = lambda letter = letter: self.jumpToLetter(letter))
            self.letter_buttons[letter] = button

        self.status = maliang.Text(self, ss((10, 270)), ss((330, 32)), fontsize = ss(14), wrap_length = ss(330))
        self.table = maliang.table.TkTable(self, data = [], header = [False, "#", "", ""], total_columns = 4, show_row_index = False, show_vertical_grid = True, show_horizontal_grid = True)
        self.table.place(x = ss(2), y = ss(310), width = ss(346), height = ss(488))
        self.table.enable_bindings("single_select", "column_select", "arrowkeys", "column_width_resize", menu = False)
        self.table.readonly_columns([1, 2, 3])
        self.table.checkbox_column(0, check_function = self._onCheck)
        self.table.set_options(font = (maliang.core.configs.Font.family, -ss(17), "normal"), header_font = (maliang.core.configs.Font.family, -ss(17), "bold"))
        self.table.set_column_widths(ss([34, 38, 165, 90]))
        for coordinates in ((1, 0, 1, 800), (349, 0, 349, 800), (0, 799, 350, 799), (0, 50, 350, 50), (10, 152, 340, 152), (0, 309, 350, 309)):
            self.create_line(ss(coordinates), width = ss(2), fill = custom.color.gray_500)
        self.renderLanguage()
        self.refreshPackages()

    def _renderStatus(self, ) -> None:
        language = self.list_language
        if self.loading:
            text = language["loading"]
        elif self.load_failed:
            text = language["load_failed"]
        elif self.filter_index == 3 and self.outdated_loading:
            text = language["checking_outdated"]
        elif self.filter_index == 3 and self.outdated_failed:
            text = language["outdated_failed"]
        elif not self.visible_packages:
            text = language["empty"]
        else:
            text = language["summary"].format(visible = len(self.visible_packages), total = len(self.packages), selected = len(self.selected_packages))
        self.status.set(text)

    def _renderPackages(self, ) -> None:
        query = self.search_input.get().strip().casefold()
        self.visible_packages = [
            package for package in self.packages
            if query in package["name"].casefold()
            and (self.filter_index != 1 or canonicalize_name(package["name"]) in self.selected_packages)
            and (self.filter_index != 2 or package.get("editable_project_location"))
            and (self.filter_index != 3 or canonicalize_name(package["name"]) in (self.outdated_packages or set()))
        ]
        self.table.deselect()
        self.table.set_sheet_data([
            [canonicalize_name(package["name"]) in self.selected_packages, index, package["name"], package["version"]]
            for index, package in enumerate(self.visible_packages, 1)
        ], reset_col_positions = False, delete_options = False)
        self.table.checkbox_header(0, checked = bool(self.visible_packages) and all(canonicalize_name(package["name"]) in self.selected_packages for package in self.visible_packages), state = "normal" if self.visible_packages else "disabled", check_function = self._onHeaderCheck, text = "")
        for letter, button in self.letter_buttons.items():
            present = any(
                (package["name"][0].upper() == letter if letter != "#" else package["name"][0].upper() not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ")
                for package in self.visible_packages
            )
            button.disable(not present)
        self._renderStatus()

    def searchPackages(self, ) -> None:
        """按包名进行大小写不敏感的本地搜索。"""

        self._renderPackages()

    def filterPackages(self, index: int | None, ) -> None:
        self.filter_index = 0 if index is None else index
        if self.filter_index == 3 and self.outdated_packages is None and not self.loading:
            self._checkOutdated()
        self._renderPackages()

    def jumpToLetter(self, letter: str, ) -> None:
        """跳到当前结果中对应首字母的第一行，不改变筛选条件。"""

        for row, package in enumerate(self.visible_packages):
            initial = package["name"][0].upper()
            if initial == letter or letter == "#" and initial not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
                self.table.select_row(row)
                self.table.see(row, 2)
                return

    def _onCheck(self, event: Any, ) -> None:
        name = canonicalize_name(self.visible_packages[event.row]["name"])
        if event.value:
            self.selected_packages.add(name)
        else:
            self.selected_packages.discard(name)
        self._renderPackages()

    def _onHeaderCheck(self, event: Any, ) -> None:
        self.selectAll(event.value)

    def selectAll(self, selected: bool, ) -> None:
        """仅勾选或取消勾选当前搜索、筛选结果。"""

        names = {canonicalize_name(package["name"]) for package in self.visible_packages}
        if selected:
            self.selected_packages.update(names)
        else:
            self.selected_packages.difference_update(names)
        self._renderPackages()

    def getSelectedPackages(self, ) -> list[dict[str, str]]:
        """返回已勾选的软件包，不受当前视图筛选影响。"""

        return [package for package in self.packages if canonicalize_name(package["name"]) in self.selected_packages]

    def refreshPackages(self, ) -> None:
        """后台读取当前环境的软件包，不阻塞界面。"""

        if self.loading:
            return
        self.loading = True
        self.load_failed = False
        self.refresh_button.disable(True)
        self._renderStatus()
        threading.Thread(target = self._loadPackages, daemon = True).start()
        self.poll_id = self.after(50, self._pollPackages)

    def _loadPackages(self, ) -> None:
        try:
            packages = core.pip_api.list_()
            self.results.put((sorted(packages, key = lambda package: package["name"].casefold()), None))
        except Exception as error:
            self.results.put((None, error))

    def _pollPackages(self, ) -> None:
        self.poll_id = None
        try:
            packages, error = self.results.get_nowait()
        except queue.Empty:
            self.poll_id = self.after(50, self._pollPackages)
            return
        self.loading = False
        self.load_failed = error is not None
        self.refresh_button.disable(False)
        if error is None:
            self.packages = packages
            self.selected_packages.intersection_update(canonicalize_name(package["name"]) for package in packages)
            self.package_revision += 1
            self.outdated_packages = None
            self.outdated_failed = False
            if self.filter_index == 3:
                self._checkOutdated()
        self._renderPackages()

    def _checkOutdated(self, ) -> None:
        """仅在需要时后台查询可升级包，复用当前快照的查询结果。"""

        if self.outdated_loading:
            return
        self.outdated_loading = True
        self.outdated_failed = False
        threading.Thread(target = self._loadOutdated, args = (self.package_revision,), daemon = True).start()
        self.outdated_poll_id = self.after(50, self._pollOutdated)

    def _loadOutdated(self, revision: int, ) -> None:
        try:
            packages = core.pip_api.list_("--outdated")
            self.outdated_results.put((revision, {canonicalize_name(package["name"]) for package in packages}, None))
        except Exception as error:
            self.outdated_results.put((revision, None, error))

    def _pollOutdated(self, ) -> None:
        self.outdated_poll_id = None
        try:
            revision, packages, error = self.outdated_results.get_nowait()
        except queue.Empty:
            self.outdated_poll_id = self.after(50, self._pollOutdated)
            return
        self.outdated_loading = False
        if revision != self.package_revision:
            if self.filter_index == 3 and not self.loading:
                self._checkOutdated()
        else:
            self.outdated_failed = error is not None
            if error is None:
                self.outdated_packages = packages
        if self.filter_index == 3:
            self._renderPackages()

class Main(custom.containers.Tk):
    """
    主窗口。
    """

    @override
    def renderLanguage(self) -> None:
        """
        渲染语言。
        """

        self.wm_title(self.data_manager.language["program_name"] + "(" + self.data_manager.language["program_subname"] + ")")

    @override
    def __init__(self, data_manager: core.data.DataManager = core.data.data_manager):
        """
        :param data_manager: 数据管理器
        :type data_manager: core.data.DataManager
        """

        super().__init__(ss((1200, 800)), title = "寒冬pip(HDpip)", data_manager = data_manager, icon = str(core.system.getBaseDir() / "assets" / "image" / "icon.png"))
        self.icon_ = maliang.PhotoImage(file = str(base_dir / "assets" / "image" / "icon.png"))
        maliang.core.configs.Env.system = "Windows11"
        maliang.core.configs.Env.auto_update = True

        self.base_canvas = maliang.Canvas(self, expand = "xy", auto_zoom = True, auto_update = True)
        self.base_canvas.place(x = 0, y = 0, width = ss(1200), height = ss(800))

        self.about_canvas = AboutCanvas(self.base_canvas, data_manager)
        self.about_canvas.place(x = 0, y = 0, width = ss(350), height = ss(150))
        self.about_canvas.create_line(ss((0, 150, 350, 150)), width = 2, fill = custom.color.gray_500)

        self.control_canvas = ControlCanvas(self.base_canvas, data_manager)
        self.control_canvas.place(x = 0, y = ss(150), width = ss(350), height = ss(240))
        self.control_canvas.create_line(ss((0, 240, 350, 240)), width = 2, fill = custom.color.gray_500)

        self.mirror_canvas = MirrorCanvas(self.base_canvas, data_manager)
        self.mirror_canvas.place(x = 0, y = ss(390), width = ss(350), height = ss(160))
        self.mirror_canvas.create_line(ss((0, 159, 350, 159)), width = 2, fill = custom.color.gray_500)

        self.link_canvas = LinkCanvas(self.base_canvas, data_manager)
        self.link_canvas.place(x = 0, y = ss(550), width = ss(350), height = ss(250))

        self.list_canvas = ListCanvas(self.base_canvas, data_manager)
        self.list_canvas.place(x = ss(350), y = 0, width = ss(350), height = ss(800))

        for canvas, height in ((self.about_canvas, 150), (self.control_canvas, 240), (self.mirror_canvas, 160), (self.link_canvas, 250)):
            canvas.create_line(ss((349, 0, 349, height)), width = ss(2), fill = custom.color.gray_500)
        self.link_canvas.create_line(ss((0, 1, 350, 1)), width = ss(2), fill = custom.color.gray_500)
        self.base_canvas.create_line(ss((700, 400, 1200, 400)), width = 2, fill = custom.color.gray_500)
        self.renderLanguage()

if __name__ == "__main__":
    import subprocess
    subprocess.Popen(
        [sys.executable, str(base_dir / "main.py")], 
        stdin = subprocess.DEVNULL, 
        stdout = subprocess.DEVNULL, 
        stderr = subprocess.DEVNULL, 
        creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    )
