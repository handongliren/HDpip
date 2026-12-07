from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, get_ident
from time import monotonic, sleep
from unittest import TestCase
from unittest.mock import Mock, call, patch

import maliang
from typing_extensions import override

from HDpip.gui import main


class TestListCanvas(TestCase):
    @override
    def setUp(self, ) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        data_dir = Path(directory.name)
        self.manager = main.core.data.DataManager()
        self.manager.custom_setting = data_dir / "setting.json"
        self.manager.custom_language_dir = data_dir / "language"
        self.manager.init()
        self.manager.getLanguage("zh-CN")
        list_patch = patch.object(main.core.pip_api, "list_")
        self.list_packages = list_patch.start()
        self.addCleanup(list_patch.stop)
        self.list_packages.return_value = [
            {"name": "zulu", "version": "5.0"},
            {"name": "beta", "version": "4.0", "editable_project_location": str(data_dir / "beta")},
            {"name": "Alpha_tool", "version": "2.0", "editable_project_location": str(data_dir / "alpha")},
            {"name": "2fast", "version": "1.0", "editable_project_location": str(data_dir / "fast")},
            {"name": "alpine", "version": "3.0"},
        ]
        self.width, self.height = main.ss((350, 800))
        self.root = maliang.Tk((self.width, self.height))
        self.addCleanup(self.closeRoot)
        self.callback_error = Mock()
        self.root.report_callback_exception = self.callback_error
        self.addCleanup(self.callback_error.assert_not_called)

    def closeRoot(self, ) -> None:
        try:
            if hasattr(self, "canvas") and self.canvas.winfo_exists():
                self.canvas.destroy()
        finally:
            self.root.destroy()

    def waitFor(self, condition, ) -> None:
        deadline = monotonic() + 3
        while True:
            self.root.update()
            if condition():
                return
            if monotonic() >= deadline:
                self.fail("Timed out waiting for the ListCanvas event loop")
            sleep(0.005)

    def loadCanvas(self, ) -> None:
        self.canvas = main.ListCanvas(self.root, self.manager)
        self.canvas.place(x = 0, y = 0, width = self.width, height = self.height)
        self.waitFor(lambda: not self.canvas.loading)

    def search(self, query: str, ) -> None:
        self.canvas.search_input.set(query)
        self.canvas.searchPackages()

    def visibleNames(self, ) -> list[str]:
        return [row[2] for row in self.canvas.table.get_sheet_data()]

    def selectedNames(self, ) -> list[str]:
        return [package["name"] for package in self.canvas.getSelectedPackages()]

    def clickHeaderCheckbox(self, ) -> None:
        """Click inside the native header checkbox, away from resize handles."""

        self.root.update()
        header = self.canvas.table.CH
        self.assertTrue(header.winfo_ismapped())
        for sequence in ("<Motion>", "<ButtonPress-1>", "<ButtonRelease-1>"):
            header.event_generate(sequence, x = 5, y = 5)
        self.root.update()

    def loadWithOutdated(self, packages: list[dict[str, str]], ) -> None:
        """Stub separate installed and outdated results without running pip."""

        self.list_packages.side_effect = lambda option = None: packages if option == "--outdated" else self.list_packages.return_value
        self.loadCanvas()

    def testInitialLoadSortsRowsAndUsesBooleanCheckboxes(self, ) -> None:
        self.loadCanvas()
        rows = self.canvas.table.get_sheet_data()
        self.assertEqual(rows, [
            [False, 1, "2fast", "1.0"],
            [False, 2, "Alpha_tool", "2.0"],
            [False, 3, "alpine", "3.0"],
            [False, 4, "beta", "4.0"],
            [False, 5, "zulu", "5.0"],
        ])
        self.assertTrue(all(row[0] is False for row in rows))
        self.assertFalse(hasattr(self.canvas, "select_all"))
        self.assertIs(self.canvas.table.headers(index = 0), False)
        self.assertEqual(self.canvas.table.get_header_checkboxes()[0]["state"], "normal")
        self.assertIsNone(self.canvas.outdated_packages)
        self.list_packages.assert_called_once_with()

    def testMouseClickTogglesCheckboxAndSelectsPackage(self, ) -> None:
        self.loadCanvas()
        table_body = self.canvas.table.MT
        self.assertTrue(table_body.winfo_ismapped())
        x = table_body.col_positions[0] - int(table_body.canvasx(0)) + 3
        y = table_body.row_positions[0] - int(table_body.canvasy(0)) + 3
        table_body.event_generate("<ButtonPress-1>", x = x, y = y)
        table_body.event_generate("<ButtonRelease-1>", x = x, y = y)
        self.root.update()
        self.assertIs(self.canvas.table.get_cell_data(0, 0), True)
        self.assertEqual(self.selectedNames(), ["2fast"])

    def testSearchMatchesTrimmedCasefoldedSubstring(self, ) -> None:
        self.loadCanvas()
        self.search("  Ha_ToOl  ")
        self.assertEqual(self.visibleNames(), ["Alpha_tool"])
        self.list_packages.assert_called_once_with()

    def testSearchClearsStaleTableRowSelection(self, ) -> None:
        self.loadCanvas()
        self.canvas.table.select_row(4)
        self.search("beta")
        self.assertEqual(self.visibleNames(), ["beta"])
        self.assertEqual(self.canvas.table.get_selected_rows(), set())

    def testSearchKeyReleaseUpdatesResults(self, ) -> None:
        self.loadCanvas()
        search_input = self.canvas.search_input
        search_input.set("beta")
        search_input.update("active", gradient_animation = False)
        search_input.generate_event("<KeyRelease>", keysym = "a", x = self.width + 10, y = self.height + 10)
        self.assertEqual(self.visibleNames(), ["beta"])

    def testNoSearchResultsShowsEmptyStatusAndDisablesSelectAll(self, ) -> None:
        self.loadCanvas()
        self.search("missing")
        self.assertEqual(self.visibleNames(), [])
        self.assertEqual(self.canvas.status.get(), self.manager.language["main", "package_list", "empty"])
        self.assertIs(self.canvas.table.headers(index = 0), False)
        self.assertEqual(self.canvas.table.get_header_checkboxes()[0]["state"], "disabled")

    def testCheckedPackageSurvivesSearchAndFilter(self, ) -> None:
        self.loadCanvas()
        self.search("zulu")
        self.canvas.selectAll(True)
        self.search("beta")
        self.assertEqual(self.visibleNames(), ["beta"])
        self.assertEqual(self.selectedNames(), ["zulu"])
        self.search("")
        self.canvas.filterPackages(2)
        self.assertNotIn("zulu", self.visibleNames())
        self.assertEqual(self.selectedNames(), ["zulu"])
        self.canvas.filterPackages(1)
        self.assertEqual(self.visibleNames(), ["zulu"])
        self.assertIs(self.canvas.table.get_cell_data(0, 0), True)

    def testSelectAllOnlyChangesVisibleRows(self, ) -> None:
        self.loadCanvas()
        self.search("zulu")
        self.canvas.selectAll(True)
        self.search("al")
        self.canvas.selectAll(True)
        self.assertEqual(self.selectedNames(), ["Alpha_tool", "alpine", "zulu"])
        self.assertIs(self.canvas.table.headers(index = 0), True)
        self.canvas.selectAll(False)
        self.assertEqual(self.selectedNames(), ["zulu"])
        self.assertIs(self.canvas.table.headers(index = 0), False)

    def testNativeHeaderClickTogglesOnlyVisibleCheckboxes(self, ) -> None:
        self.loadCanvas()
        self.search("zulu")
        self.canvas.selectAll(True)
        self.search("al")
        self.clickHeaderCheckbox()
        self.assertIs(self.canvas.table.headers(index = 0), True)
        self.assertEqual([row[0] for row in self.canvas.table.get_sheet_data()], [True, True])
        self.assertEqual(self.selectedNames(), ["Alpha_tool", "alpine", "zulu"])
        self.clickHeaderCheckbox()
        self.assertIs(self.canvas.table.headers(index = 0), False)
        self.assertEqual([row[0] for row in self.canvas.table.get_sheet_data()], [False, False])
        self.assertEqual(self.selectedNames(), ["zulu"])

    def testHeaderTracksIndividualCheckboxesAndSearch(self, ) -> None:
        self.loadCanvas()
        self.search("al")
        self.canvas.table.MT.click_checkbox(0, 0)
        self.assertIs(self.canvas.table.headers(index = 0), False)
        self.canvas.table.MT.click_checkbox(1, 0)
        self.assertIs(self.canvas.table.headers(index = 0), True)
        self.canvas.table.MT.click_checkbox(1, 0)
        self.assertIs(self.canvas.table.headers(index = 0), False)
        self.search("tool")
        self.assertIs(self.canvas.table.headers(index = 0), True)
        self.search("missing")
        self.clickHeaderCheckbox()
        self.assertIs(self.canvas.table.headers(index = 0), False)
        self.assertEqual(self.canvas.table.get_header_checkboxes()[0]["state"], "disabled")
        self.assertEqual(self.selectedNames(), ["Alpha_tool"])
        self.search("tool")
        self.assertIs(self.canvas.table.headers(index = 0), True)
        self.assertEqual(self.canvas.table.get_header_checkboxes()[0]["state"], "normal")

    def testNativeHeaderDeselectSafelyRemovesVisibleSelectedRows(self, ) -> None:
        self.loadCanvas()
        self.canvas.selectAll(True)
        self.canvas.filterPackages(1)
        self.search("al")
        self.assertIs(self.canvas.table.headers(index = 0), True)
        self.clickHeaderCheckbox()
        self.assertEqual(self.visibleNames(), [])
        self.assertEqual(self.selectedNames(), ["2fast", "beta", "zulu"])
        self.assertIs(self.canvas.table.headers(index = 0), False)
        self.assertEqual(self.canvas.table.get_header_checkboxes()[0]["state"], "disabled")
        self.search("")
        self.assertEqual(self.visibleNames(), ["2fast", "beta", "zulu"])
        self.assertIs(self.canvas.table.headers(index = 0), True)

    def testUncheckingRemovesRowFromSelectedFilter(self, ) -> None:
        self.loadCanvas()
        self.search("al")
        self.canvas.selectAll(True)
        self.search("")
        self.canvas.filterPackages(1)
        self.canvas.table.MT.click_checkbox(0, 0)
        self.assertEqual(self.visibleNames(), ["alpine"])
        self.assertEqual(self.selectedNames(), ["alpine"])

    def testEditableFilterCombinesWithSearch(self, ) -> None:
        self.loadCanvas()
        self.canvas.filterPackages(2)
        self.assertEqual(self.visibleNames(), ["2fast", "Alpha_tool", "beta"])
        self.search("al")
        self.assertEqual(self.visibleNames(), ["Alpha_tool"])
        self.canvas.filterPackages(0)
        self.assertEqual(self.visibleNames(), ["Alpha_tool", "alpine"])

    def testLetterJumpUsesFirstMatchingRowInCurrentResults(self, ) -> None:
        self.loadCanvas()
        self.canvas.jumpToLetter("A")
        self.assertEqual(self.canvas.table.get_selected_rows(), {1})
        self.canvas.jumpToLetter("#")
        self.assertEqual(self.canvas.table.get_selected_rows(), {0})
        self.search("pine")
        self.assertTrue(self.canvas.letter_buttons["#"].disabled)
        self.canvas.jumpToLetter("A")
        self.assertEqual(self.canvas.table.get_selected_rows(), {0})
        self.canvas.jumpToLetter("#")
        self.assertEqual(self.canvas.table.get_selected_rows(), {0})
        self.assertEqual(self.visibleNames(), ["alpine"])

    def testOutdatedFilterQueriesInBackgroundAndShowsInstalledVersions(self, ) -> None:
        ui_thread = get_ident()
        query_threads = []

        def listPackages(option = None, ):
            if option == "--outdated":
                query_threads.append(get_ident())
                return [
                    {"name": "ALPHA-TOOL", "version": "2.0", "latest_version": "8.0"},
                    {"name": "zulu", "version": "5.0", "latest_version": "9.0"},
                    {"name": "not-installed", "version": "1.0", "latest_version": "3.0"},
                ]
            return self.list_packages.return_value

        self.list_packages.side_effect = listPackages
        self.loadCanvas()
        self.canvas.filter_option.set(2, callback = True)
        self.list_packages.assert_called_once_with()
        self.canvas.filter_option.set(3, callback = True)
        self.waitFor(lambda: not self.canvas.outdated_loading)
        self.assertEqual(self.list_packages.call_args_list, [call(), call("--outdated")])
        self.assertEqual(len(query_threads), 1)
        self.assertNotEqual(query_threads[0], ui_thread)
        self.assertEqual(self.canvas.table.get_sheet_data(), [
            [False, 1, "Alpha_tool", "2.0"],
            [False, 2, "zulu", "5.0"],
        ])

    def testOutdatedCombinesWithSearchAndLetterJump(self, ) -> None:
        self.loadWithOutdated([{"name": "alpha-tool"}, {"name": "zulu"}])
        self.search("al")
        self.canvas.filterPackages(3)
        self.waitFor(lambda: not self.canvas.outdated_loading)
        self.assertEqual(self.visibleNames(), ["Alpha_tool"])
        self.assertTrue(self.canvas.letter_buttons["Z"].disabled)
        self.canvas.jumpToLetter("Z")
        self.assertEqual(self.canvas.table.get_selected_rows(), set())
        self.canvas.jumpToLetter("A")
        self.assertEqual(self.canvas.table.get_selected_rows(), {0})
        self.search("")
        self.canvas.jumpToLetter("Z")
        self.assertEqual(self.canvas.table.get_selected_rows(), {1})
        self.assertEqual(self.visibleNames(), ["Alpha_tool", "zulu"])
        self.assertEqual(self.list_packages.call_args_list, [call(), call("--outdated")])

    def testOutdatedReentryUsesCacheUntilPackageRefresh(self, ) -> None:
        outdated = [{"name": "beta"}]
        self.loadWithOutdated(outdated)
        self.canvas.filterPackages(3)
        self.waitFor(lambda: not self.canvas.outdated_loading)
        self.assertEqual(self.visibleNames(), ["beta"])
        self.canvas.filterPackages(0)
        self.canvas.filterPackages(3)
        self.assertEqual(self.visibleNames(), ["beta"])
        self.assertEqual(self.list_packages.call_args_list, [call(), call("--outdated")])
        outdated[:] = [{"name": "zulu"}]
        self.canvas.refreshPackages()
        self.waitFor(lambda: not self.canvas.loading and not self.canvas.outdated_loading)
        self.assertEqual(self.visibleNames(), ["zulu"])
        self.assertEqual(self.list_packages.call_args_list, [call(), call("--outdated"), call(), call("--outdated")])

    def testPendingOutdatedCheckKeepsUiResponsiveAndCoalesces(self, ) -> None:
        started = Event()
        release = Event()

        def delayedList(option = None, ):
            if option == "--outdated":
                started.set()
                if not release.wait(5):
                    raise RuntimeError("Update check was not released by the UI")
                return [{"name": "alpha-tool"}, {"name": "beta"}]
            return self.list_packages.return_value

        self.list_packages.side_effect = delayedList
        self.loadCanvas()
        try:
            self.canvas.filterPackages(3)
            self.waitFor(started.is_set)
            self.assertTrue(self.canvas.outdated_loading)
            self.assertEqual(self.canvas.status.get(), self.canvas.list_language["checking_outdated"])
            self.canvas.filterPackages(0)
            self.search("beta")
            self.assertEqual(self.visibleNames(), ["beta"])
            self.canvas.filterPackages(3)
            self.assertEqual(self.visibleNames(), [])
            self.assertEqual(self.list_packages.call_args_list, [call(), call("--outdated")])
        finally:
            release.set()
        self.waitFor(lambda: not self.canvas.outdated_loading)
        self.assertFalse(self.canvas.outdated_failed)
        self.assertEqual(self.visibleNames(), ["beta"])

    def testBackgroundOutdatedResultPreservesOtherFilterNavigation(self, ) -> None:
        started = Event()
        release = Event()

        def listPackages(option = None, ):
            if option == "--outdated":
                started.set()
                release.wait(5)
                return [{"name": "beta"}]
            return self.list_packages.return_value

        self.list_packages.side_effect = listPackages
        self.loadCanvas()
        try:
            self.canvas.filterPackages(3)
            self.waitFor(started.is_set)
            self.canvas.filterPackages(0)
            self.canvas.jumpToLetter("Z")
            self.assertEqual(self.canvas.table.get_selected_rows(), {4})
        finally:
            release.set()
        self.waitFor(lambda: not self.canvas.outdated_loading)
        self.assertEqual(self.canvas.table.get_selected_rows(), {4})
        self.assertEqual(self.visibleNames(), ["2fast", "Alpha_tool", "alpine", "beta", "zulu"])

    def testOutdatedFailureHasDistinctStatusAndRefreshRetries(self, ) -> None:
        fail_check = True

        def listPackages(option = None, ):
            if option == "--outdated":
                if fail_check:
                    raise RuntimeError("Update check failed")
                return []
            return self.list_packages.return_value

        self.list_packages.side_effect = listPackages
        self.loadCanvas()
        self.canvas.filterPackages(3)
        self.waitFor(lambda: not self.canvas.outdated_loading)
        self.assertEqual(self.visibleNames(), [])
        self.assertTrue(self.canvas.outdated_failed)
        self.assertEqual(self.canvas.status.get(), self.canvas.list_language["outdated_failed"])
        self.assertNotEqual(self.canvas.status.get(), self.canvas.list_language["empty"])
        self.assertFalse(self.canvas.refresh_button.disabled)
        fail_check = False
        self.canvas.refreshPackages()
        self.waitFor(lambda: not self.canvas.loading and not self.canvas.outdated_loading)
        self.assertFalse(self.canvas.outdated_failed)
        self.assertEqual(self.canvas.status.get(), self.canvas.list_language["empty"])
        self.canvas.filterPackages(0)
        self.canvas.filterPackages(3)
        self.assertEqual(self.list_packages.call_args_list, [call(), call("--outdated"), call(), call("--outdated")])

    def testRefreshDropsOutdatedResultFromPreviousPackageRevision(self, ) -> None:
        stale_started = Event()
        stale_release = Event()
        fresh_started = Event()
        fresh_release = Event()

        def listPackages(option = None, ):
            if option != "--outdated":
                return self.list_packages.return_value
            if not stale_started.is_set():
                stale_started.set()
                stale_release.wait(5)
                return [{"name": "beta"}]
            fresh_started.set()
            fresh_release.wait(5)
            return [{"name": "zulu"}]

        self.list_packages.side_effect = listPackages
        self.loadCanvas()
        revision = self.canvas.package_revision
        try:
            self.canvas.filterPackages(3)
            self.waitFor(stale_started.is_set)
            self.list_packages.return_value = [{"name": "beta", "version": "9.0"}, {"name": "zulu", "version": "6.0"}]
            self.canvas.refreshPackages()
            self.waitFor(lambda: not self.canvas.loading)
            self.assertGreater(self.canvas.package_revision, revision)
            self.assertIsNone(self.canvas.outdated_packages)
            self.assertFalse(fresh_started.is_set())
            stale_release.set()
            self.waitFor(fresh_started.is_set)
            self.assertTrue(self.canvas.outdated_loading)
            self.assertIsNone(self.canvas.outdated_packages)
            self.assertEqual(self.visibleNames(), [])
        finally:
            stale_release.set()
            fresh_release.set()
        self.waitFor(lambda: not self.canvas.outdated_loading)
        self.assertEqual(self.canvas.table.get_sheet_data(), [[False, 1, "zulu", "6.0"]])
        self.assertEqual(self.list_packages.call_args_list, [call(), call("--outdated"), call(), call("--outdated")])

    def testInitialLoadFailureCanBeRetried(self, ) -> None:
        self.list_packages.side_effect = RuntimeError("pip list failed")
        self.loadCanvas()
        self.assertEqual(self.visibleNames(), [])
        self.assertEqual(self.canvas.status.get(), self.manager.language["main", "package_list", "load_failed"])
        self.assertFalse(self.canvas.refresh_button.disabled)
        self.list_packages.side_effect = None
        self.canvas.refreshPackages()
        self.waitFor(lambda: not self.canvas.loading)
        self.assertEqual(len(self.visibleNames()), 5)
        self.assertFalse(self.canvas.load_failed)

    def testFailedRefreshPreservesRowsAndSelection(self, ) -> None:
        self.loadCanvas()
        self.search("al")
        self.canvas.selectAll(True)
        rows = self.canvas.table.get_sheet_data()
        self.list_packages.side_effect = RuntimeError("refresh failed")
        self.canvas.refreshPackages()
        self.waitFor(lambda: not self.canvas.loading)
        self.assertEqual(self.canvas.table.get_sheet_data(), rows)
        self.assertEqual(self.selectedNames(), ["Alpha_tool", "alpine"])
        self.assertEqual(self.canvas.status.get(), self.manager.language["main", "package_list", "load_failed"])

    def testRefreshRetainsCanonicalSelectionAndDropsRemovedPackages(self, ) -> None:
        self.loadCanvas()
        self.search("al")
        self.canvas.selectAll(True)
        self.search("")
        replacement = {"name": "alpha-tool", "version": "6.0"}
        self.list_packages.return_value = [{"name": "beta", "version": "4.0"}, replacement]
        self.canvas.refreshPackages()
        self.waitFor(lambda: not self.canvas.loading)
        self.assertEqual(self.visibleNames(), ["alpha-tool", "beta"])
        self.assertEqual(self.canvas.getSelectedPackages(), [replacement])
        self.assertIs(self.canvas.table.get_cell_data(0, 0), True)
        self.assertIs(self.canvas.table.get_cell_data(1, 0), False)
        self.list_packages.return_value = [replacement, {"name": "alpine", "version": "3.1"}]
        self.canvas.refreshPackages()
        self.waitFor(lambda: not self.canvas.loading)
        self.assertEqual(self.selectedNames(), ["alpha-tool"])

    def testRefreshRequestsCoalesceWhileWorkerIsRunning(self, ) -> None:
        self.loadCanvas()
        started = Event()
        release = Event()

        def delayedList():
            started.set()
            release.wait(5)
            return self.list_packages.return_value

        self.list_packages.side_effect = delayedList
        self.canvas.refreshPackages()
        try:
            self.waitFor(started.is_set)
            self.assertTrue(self.canvas.refresh_button.disabled)
            self.canvas.refreshPackages()
            self.assertEqual(self.list_packages.call_count, 2)
        finally:
            release.set()
        self.waitFor(lambda: not self.canvas.loading)
        self.assertFalse(self.canvas.refresh_button.disabled)
        self.assertEqual(self.list_packages.call_count, 2)

    def testDestroyCancelsPendingPollAndUnsubscribesLanguage(self, ) -> None:
        self.loadCanvas()
        self.waitFor(lambda: self.canvas.table.after_redraw_id is None)
        started = Event()
        release = Event()

        def delayedList():
            started.set()
            release.wait(5)
            return self.list_packages.return_value

        self.list_packages.side_effect = delayedList
        errors = []
        self.root.tk.createcommand("bgerror", errors.append)
        self.canvas.refreshPackages()
        try:
            self.waitFor(started.is_set)
            self.assertIn(self.canvas.onLanguageChange, self.manager.language.event_list)
            self.canvas.table.set_refresh_timer(True)
            self.assertIsNotNone(self.canvas.table.after_redraw_id)
            self.canvas.destroy()
            self.assertIsNone(self.canvas.poll_id)
            self.assertIsNone(self.canvas.table.after_redraw_id)
            self.assertEqual(self.manager.language.event_list, [])
        finally:
            release.set()
        self.waitFor(lambda: not self.canvas.results.empty())
        elapsed = Event()
        self.root.after(75, elapsed.set)
        self.waitFor(elapsed.is_set)
        self.manager.getLanguage("en")
        self.assertEqual(errors, [])

    def testDestroyCancelsOutdatedPollWhileWorkerFinishes(self, ) -> None:
        started = Event()
        release = Event()

        def delayedList(option = None, ):
            if option == "--outdated":
                started.set()
                release.wait(5)
                return [{"name": "beta"}]
            return self.list_packages.return_value

        self.list_packages.side_effect = delayedList
        self.loadCanvas()
        errors = []
        self.root.tk.createcommand("bgerror", errors.append)
        try:
            self.canvas.filterPackages(3)
            self.waitFor(started.is_set)
            poll_id = self.canvas.outdated_poll_id
            self.assertIsNotNone(poll_id)
            self.canvas.destroy()
            self.assertIsNone(self.canvas.outdated_poll_id)
            self.assertNotIn(poll_id, self.root.tk.splitlist(self.root.tk.call("after", "info")))
        finally:
            release.set()
        self.waitFor(lambda: not self.canvas.outdated_results.empty())
        elapsed = Event()
        self.root.after(75, elapsed.set)
        self.waitFor(elapsed.is_set)
        self.assertEqual(errors, [])

    def testLanguageSwitchRetainsQueryFilterAndSelection(self, ) -> None:
        self.loadCanvas()
        self.search("al")
        self.canvas.filter_option.set(2, callback = True)
        self.canvas.selectAll(True)
        previous_title = self.canvas.title.get()
        previous_headers = list(self.canvas.table.headers())
        self.manager.setting["language"] = "en"
        language = self.manager.language["main", "package_list"]
        self.assertNotEqual(self.canvas.title.get(), previous_title)
        self.assertNotEqual(self.canvas.table.headers(), previous_headers)
        self.assertEqual(self.canvas.title.get(), language["title"])
        headers = self.canvas.table.headers()
        self.assertIs(headers[0], True)
        self.assertEqual(headers[1:], language["headers"][1:])
        self.assertEqual(self.canvas.search_input.get(), "al")
        self.assertEqual(self.canvas.filter_option.get(), 2)
        self.canvas.searchPackages()
        self.assertEqual(self.visibleNames(), ["Alpha_tool"])
        self.assertEqual(self.selectedNames(), ["Alpha_tool"])
        self.assertIs(self.canvas.table.get_cell_data(0, 0), True)
        self.list_packages.assert_called_once_with()

    def testLegacyCustomLanguageUsesBuiltInListLabels(self, ) -> None:
        del self.manager.language.data["main"]["package_list"]
        self.loadCanvas()
        self.assertEqual(self.canvas.title.get(), "Packages")
        self.manager.language.data["main"]["package_list"] = {"title": "Custom packages"}
        self.manager.language.notifyEvent("load", {})
        self.assertEqual(self.canvas.title.get(), "Custom packages")
        self.assertEqual(self.canvas.search_button.get(), "Search")
        self.assertEqual(self.visibleNames(), ["2fast", "Alpha_tool", "alpine", "beta", "zulu"])

    def testLegacyThreeFilterLabelsKeepIndicesAndAppendOutdated(self, ) -> None:
        self.manager.language.data["main"]["package_list"]["filters"] = ["Custom All", "Custom Selected", "Custom Editable"]
        self.loadWithOutdated([{"name": "zulu"}])
        self.assertEqual(self.canvas.filter_option.text, ("Custom All", "Custom Selected", "Custom Editable", "Outdated"))
        self.canvas.filter_option.set(2, callback = True)
        self.assertEqual(self.visibleNames(), ["2fast", "Alpha_tool", "beta"])
        self.list_packages.assert_called_once_with()
        self.canvas.filter_option.set(3, callback = True)
        self.waitFor(lambda: not self.canvas.outdated_loading)
        self.assertEqual(self.visibleNames(), ["zulu"])
