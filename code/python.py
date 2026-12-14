from typing import Any, List
import json
import threading
import traceback

from java import dynamic_proxy, jclass, jlong
from java.util import ArrayList

from org.telegram.messenger import (
    MessagesController,
    UserConfig,
    ChatObject,
    NotificationCenter,
    AndroidUtilities,
)
from org.telegram.tgnet import ConnectionsManager, TLRPC

from base_plugin import BasePlugin, MethodHook
from android_utils import run_on_ui_thread
from client_utils import get_last_fragment, send_request, RequestCallback
from hook_utils import find_class, get_private_field, set_private_field
from ui.settings import Header, Switch, Divider, Text
from ui.alert import AlertDialogBuilder
from ui.bulletin import BulletinHelper

__id__ = "archiver"
__name__ = "Archiver"
__description__ = ("[EN]: Automatic chat archiver: archive bots, channels, groups and more.\n\n"
                   "[RU]: Автоматический архиватор: архивируйте ботов, каналы, группы и другое.")
__author__ = "@itNotMax - @MaxExteraPlugins"
__version__ = "1.2.6"
__icon__ = "MaxExteraPluginsStickers/31"
__min_version__ = "12.10.6"
__app_version__ = ">=12.1.1"
__sdk_version__ = ">=1.4.3.3"

SETTING_PRIVATE = "archive_private"
SETTING_BOTS = "archive_bots"
SETTING_GROUPS = "archive_groups"
SETTING_SUPERGROUPS = "archive_supergroups"
SETTING_CHANNELS = "archive_channels"
SETTING_EXCEPTIONS = "exceptions"

_lock = threading.Lock()
_plugin_ref = None


class L:
    _T = {
        # Account
        "current_account": {
            "ru": "Текущий аккаунт: {0}",
            "en": "Current account: {0}",
        },
        "account_hint": {
            "ru": "Настройки плагина и список исключений настраиваются раздельно для каждого аккаунта.",
            "en": "Plugin settings and exceptions are configured separately for each account.",
        },
        # Chat types
        "header_chat_types": {
            "ru": "Типы чатов для архивации",
            "en": "Chat types to archive",
        },
        "setting_private": {
            "ru": "Личные сообщения",
            "en": "Private chats",
        },
        "setting_private_sub": {
            "ru": "Архивировать личные переписки с пользователями",
            "en": "Archive private chats with users",
        },
        "setting_bots": {
            "ru": "Боты",
            "en": "Bots",
        },
        "setting_bots_sub": {
            "ru": "Архивировать чаты с ботами",
            "en": "Archive chats with bots",
        },
        "setting_groups": {
            "ru": "Группы",
            "en": "Groups",
        },
        "setting_groups_sub": {
            "ru": "Архивировать обычные группы",
            "en": "Archive basic groups",
        },
        "setting_supergroups": {
            "ru": "Супергруппы",
            "en": "Supergroups",
        },
        "setting_supergroups_sub": {
            "ru": "Архивировать супергруппы",
            "en": "Archive supergroups",
        },
        "setting_channels": {
            "ru": "Каналы",
            "en": "Channels",
        },
        "setting_channels_sub": {
            "ru": "Архивировать каналы",
            "en": "Archive channels",
        },
        # Exceptions
        "header_exceptions": {
            "ru": "Исключения",
            "en": "Exceptions",
        },
        "exceptions_title": {
            "ru": "Список исключений",
            "en": "Exceptions list",
        },
        "exceptions_sub": {
            "ru": "Чаты, которые не будут архивироваться ({0})",
            "en": "Chats that will not be archived ({0})",
        },
        "add_exceptions": {
            "ru": "Добавить исключения",
            "en": "Add exceptions",
        },
        "add_exceptions_sub": {
            "ru": "Выбрать чаты через нативный диалог Telegram",
            "en": "Select chats via native Telegram picker",
        },
        "exceptions_list_header": {
            "ru": "Исключения ({0})",
            "en": "Exceptions ({0})",
        },
        "no_exceptions": {
            "ru": "Нет исключений",
            "en": "No exceptions",
        },
        "no_exceptions_sub": {
            "ru": "Нажмите «Добавить исключения», чтобы выбрать чаты",
            "en": "Tap 'Add exceptions' to select chats",
        },
        "clear_all_exceptions": {
            "ru": "Очистить все исключения",
            "en": "Clear all exceptions",
        },
        "clear_all_confirm_title": {
            "ru": "Очистить исключения?",
            "en": "Clear exceptions?",
        },
        "clear_all_confirm_msg": {
            "ru": "Все исключения для этого аккаунта будут удалены.",
            "en": "All exceptions for this account will be removed.",
        },
        "remove_exception_title": {
            "ru": "Удалить из исключений?",
            "en": "Remove from exceptions?",
        },
        "remove_exception_confirm": {
            "ru": "Удалить «{0}» из списка исключений?",
            "en": "Remove '{0}' from exceptions list?",
        },
        "remove": {
            "ru": "Удалить",
            "en": "Remove",
        },
        "cancel": {
            "ru": "Отмена",
            "en": "Cancel",
        },
        "clear": {
            "ru": "Очистить",
            "en": "Clear",
        },
        "exceptions_cleared": {
            "ru": "Исключения очищены",
            "en": "Exceptions cleared",
        },
        "exception_removed": {
            "ru": "Чат удален из исключений",
            "en": "Chat removed from exceptions",
        },
        "exceptions_added": {
            "ru": "Добавлено исключений: {0}",
            "en": "Exceptions added: {0}",
        },
        "no_new_exceptions": {
            "ru": "Новых исключений не добавлено",
            "en": "No new exceptions added",
        },
        # Chat types in exception subtext
        "type_bot": {
            "ru": "Бот",
            "en": "Bot",
        },
        "type_user": {
            "ru": "Личные сообщения",
            "en": "Private chat",
        },
        "type_group": {
            "ru": "Группа",
            "en": "Group",
        },
        "type_supergroup": {
            "ru": "Супергруппа",
            "en": "Supergroup",
        },
        "type_channel": {
            "ru": "Канал",
            "en": "Channel",
        },
        "type_chat": {
            "ru": "Чат",
            "en": "Chat",
        },
        # Archive results
        "archived_result": {
            "ru": "Архивировано: {0} чатов",
            "en": "Archived: {0} chats",
        },
        "no_chats_to_archive": {
            "ru": "Нет чатов для архивации",
            "en": "No chats to archive",
        },
    }

    @classmethod
    def g(cls, key: str, *args) -> str:
        is_ru = True
        try:
            account = int(UserConfig.selectedAccount)
            mc = MessagesController.getInstance(account)
            if mc is not None:
                code = str(getattr(mc, "suggestedLangCode", "") or "").lower()
                if code.startswith("ru"):
                    is_ru = True
                elif code:
                    is_ru = False
                else:
                    from java.util import Locale
                    code2 = str(Locale.getDefault().getLanguage()).lower()
                    is_ru = code2.startswith("ru")
        except Exception:
            pass

        entry = cls._T.get(key)
        if not entry:
            return key
        val = entry.get("ru" if is_ru else "en", entry.get("en", key))
        if args:
            try:
                return val.format(*args)
            except Exception:
                return val
        return val


def _activity():
    try:
        f = get_last_fragment()
        if f is not None:
            return f.getParentActivity()
    except Exception:
        pass
    return None


def _find_current_fragment(view=None):
    try:
        f = get_last_fragment()
        if f is not None:
            return f
    except Exception:
        pass
    if view is not None:
        try:
            ctx = view.getContext()
            while ctx is not None:
                if hasattr(ctx, "getActionBarLayout"):
                    layout = ctx.getActionBarLayout()
                    if layout is not None:
                        f = layout.getLastFragment()
                        if f is not None:
                            return f
                if hasattr(ctx, "getBaseContext"):
                    ctx = ctx.getBaseContext()
                else:
                    break
        except Exception:
            pass
    try:
        act = _activity()
        if act is not None and hasattr(act, "getActionBarLayout"):
            layout = act.getActionBarLayout()
            if layout is not None:
                return layout.getLastFragment()
    except Exception:
        pass
    return None


def _get_account_title(account: int) -> str:
    try:
        user = UserConfig.getInstance(int(account)).getCurrentUser()
        if user is not None:
            name_parts = []
            if user.first_name:
                name_parts.append(str(user.first_name))
            if user.last_name:
                name_parts.append(str(user.last_name))
            name = " ".join(name_parts).strip()
            if name:
                return name
            if user.username:
                return "@" + str(user.username)
    except Exception:
        pass
    return "Account %d" % (int(account) + 1)


def _acc_key(key: str, account: int) -> str:
    return "acc_%d_%s" % (int(account), key)


def _get_account_setting(plugin, key: str, account: int, default=False):
    k = _acc_key(key, account)
    val = plugin.get_setting(k, None)
    if val is not None:
        return val
    if account == 0:
        legacy_val = plugin.get_setting(key, None)
        if legacy_val is not None:
            plugin.set_setting(k, legacy_val)
            return legacy_val
    return default


def _get_account_exceptions(plugin, account: int) -> set:
    k = _acc_key(SETTING_EXCEPTIONS, account)
    raw = plugin.get_setting(k, None)
    if raw is None and account == 0:
        raw = plugin.get_setting(SETTING_EXCEPTIONS, None)
    if not raw:
        return set()
    try:
        data = json.loads(str(raw))
        return set(int(x) for x in data if int(x) != 0)
    except Exception:
        return set()


def _save_account_exceptions(plugin, account: int, exceptions: set):
    k = _acc_key(SETTING_EXCEPTIONS, account)
    ids = sorted(list(exceptions))
    plugin.set_setting(k, json.dumps(ids), reload_settings=True)
    _invalidate_archiver_cache(account)


def _get_dialog_type(did, mc):
    if did > 0:
        user = mc.getUser(jlong(did))
        if user is not None and getattr(user, "bot", False):
            return "bot"
        return "private"
    else:
        chat = mc.getChat(jlong(-did))
        if chat is None:
            return "unknown"
        if ChatObject.isChannel(chat):
            if getattr(chat, "megagroup", False):
                return "supergroup"
            return "channel"
        return "group"


def _get_dialog_info(did, mc):
    title = ""
    icon = "msg_groups"
    subtext = ""
    try:
        if did > 0:
            user = mc.getUser(jlong(did))
            if user is not None:
                name_parts = []
                if user.first_name:
                    name_parts.append(str(user.first_name))
                if user.last_name:
                    name_parts.append(str(user.last_name))
                title = " ".join(name_parts).strip() or str(user.username or "") or ("ID: %d" % did)
                if getattr(user, "bot", False):
                    icon = "msg_bot"
                    subtext = L.g("type_bot")
                else:
                    icon = "msg_contacts"
                    subtext = L.g("type_user")
                if user.username:
                    subtext = "@%s • %s" % (user.username, subtext)
            else:
                title = "ID: %d" % did
                icon = "msg_contacts"
                subtext = L.g("type_user")
        else:
            chat = mc.getChat(jlong(-did))
            if chat is not None:
                title = str(chat.title or ("ID: %d" % did))
                if ChatObject.isChannel(chat):
                    if getattr(chat, "megagroup", False):
                        icon = "msg_groups"
                        subtext = L.g("type_supergroup")
                    else:
                        icon = "msg_channel"
                        subtext = L.g("type_channel")
                else:
                    icon = "msg_groups"
                    subtext = L.g("type_group")
                if getattr(chat, "username", None):
                    subtext = "@%s • %s" % (chat.username, subtext)
            else:
                title = "ID: %d" % did
                icon = "msg_channel"
                subtext = L.g("type_chat")
    except Exception:
        title = "ID: %d" % did
        icon = "msg_help"
        subtext = ""
    return title, icon, subtext


def _get_selected_types(plugin, account: int):
    types = []
    if _get_account_setting(plugin, SETTING_PRIVATE, account, False):
        types.append("private")
    if _get_account_setting(plugin, SETTING_BOTS, account, False):
        types.append("bot")
    if _get_account_setting(plugin, SETTING_GROUPS, account, False):
        types.append("group")
    if _get_account_setting(plugin, SETTING_SUPERGROUPS, account, False):
        types.append("supergroup")
    if _get_account_setting(plugin, SETTING_CHANNELS, account, False):
        types.append("channel")
    return types


_selected_types_cache = {}
_exceptions_cache = {}


def _invalidate_archiver_cache(account=None):
    if account is None:
        _selected_types_cache.clear()
        _exceptions_cache.clear()
    else:
        acc = int(account)
        _selected_types_cache.pop(acc, None)
        _exceptions_cache.pop(acc, None)


def _archive_dialogs(dialog_ids, account, mc, plugin):
    if not dialog_ids:
        return 0

    try:
        unique_ids = list(dict.fromkeys(int(d) for d in dialog_ids if d))
        if not unique_ids:
            return 0
        acc = int(account)
        total_sent = 0
        archived_dids = []

        # Chunk by 80 peers per RPC to avoid server limits
        for start in range(0, len(unique_ids), 80):
            batch = unique_ids[start:start + 80]
            req = TLRPC.TL_folders_editPeerFolders()
            req.folder_peers = ArrayList()

            for did in batch:
                try:
                    peer = mc.getInputPeer(jlong(did))
                    if peer is None:
                        continue
                    folder_peer = TLRPC.TL_inputFolderPeer()
                    folder_peer.folder_id = 1
                    folder_peer.peer = peer
                    req.folder_peers.add(folder_peer)
                    archived_dids.append(did)
                except Exception as e:
                    plugin.log("archiver[acc=%d]: error building peer for %d: %s" % (acc, did, repr(e)))

            if req.folder_peers.size() == 0:
                continue

            total_sent += req.folder_peers.size()
            cb = RequestCallback(lambda r, e: plugin.log(
                "archiver[acc=%d]: server response err=%s" % (acc, repr(e))), acc)
            try:
                ConnectionsManager.getInstance(acc).sendRequest(req, cb)
            except Exception:
                send_request(req, cb, account=acc)

        if archived_dids:
            def _ui_update():
                try:
                    for did in archived_dids:
                        dialog = mc.dialogs_dict.get(jlong(did))
                        if dialog is not None:
                            dialog.folder_id = 1
                    NotificationCenter.getInstance(acc).postNotificationName(
                        NotificationCenter.dialogsNeedReload
                    )
                except Exception:
                    pass
            run_on_ui_thread(_ui_update)

        return total_sent
    except Exception as e:
        plugin.log("archiver[acc=%d]: _archive_dialogs exception: %s" % (account, repr(e)))
        return 0


def _run_archive(plugin, account=None):
    with _lock:
        try:
            if account is None:
                account = int(UserConfig.selectedAccount)
            else:
                account = int(account)

            mc = MessagesController.getInstance(account)
            if mc is None:
                plugin.log("archiver[acc=%d]: MessagesController is None" % account)
                return

            selected = set(_get_selected_types(plugin, account))
            _selected_types_cache[account] = selected
            if not selected:
                return

            exceptions = set(_get_account_exceptions(plugin, account))
            _exceptions_cache[account] = exceptions

            # Snapshot dialogs_dict safely on UI thread (LongSparseArray is not thread-safe)
            to_archive = []
            done_ev = threading.Event()
            def _scan_ui():
                try:
                    dialogs = mc.dialogs_dict
                    for i in range(dialogs.size()):
                        did = int(dialogs.keyAt(i))
                        if did == 0 or did in exceptions:
                            continue
                        dialog = dialogs.get(jlong(did))
                        if dialog is None:
                            continue
                        if int(getattr(dialog, "folder_id", 0)) == 1:
                            continue
                        if _get_dialog_type(did, mc) in selected:
                            to_archive.append(did)
                except Exception as ex:
                    plugin.log("archiver[acc=%d]: scan_ui error: %s" % (account, repr(ex)))
                finally:
                    done_ev.set()
            run_on_ui_thread(_scan_ui)
            done_ev.wait(timeout=5.0)

            if to_archive:
                archived = _archive_dialogs(to_archive, account, mc, plugin)
                final_count = archived
                run_on_ui_thread(lambda: BulletinHelper.show_info(L.g("archived_result", final_count)))
            else:
                run_on_ui_thread(lambda: BulletinHelper.show_info(L.g("no_chats_to_archive")))

        except Exception as e:
            plugin.log("archiver[acc=%d]: _run_archive exception: %s" % (account, repr(e)))


def _on_switch_changed(plugin, key, value, account):
    _invalidate_archiver_cache(account)
    plugin.log("archiver[acc=%d]: on_change key=%s value=%s" % (account, key, repr(value)))
    if value:
        threading.Thread(target=_run_archive, args=(plugin, account), daemon=True).start()


def _open_exceptions_picker(plugin, account, *args):
    view = args[0] if args else None

    def _ui():
        try:
            frag = _find_current_fragment(view)
            if not frag:
                plugin.log("archiver: fragment not found in _open_exceptions_picker")
                return

            USA = jclass("org.telegram.ui.UsersSelectActivity")
            DelCls = None
            try:
                DelCls = jclass("org.telegram.ui.UsersSelectActivity$FilterUsersActivityDelegate")
            except Exception:
                try:
                    DelCls = getattr(USA, "FilterUsersActivityDelegate", None)
                except Exception:
                    pass

            if USA is None or DelCls is None:
                plugin.log("archiver: UsersSelectActivity or FilterUsersActivityDelegate class not found")
                return

            act = None
            try:
                act = USA(False, ArrayList(), 0)
            except Exception:
                try:
                    act = USA(True, ArrayList(), 0)
                except Exception:
                    try:
                        act = USA(0)
                    except Exception as e0:
                        plugin.log("archiver: USA ctor error: %s" % repr(e0))
                        return

            try:
                act.noChatTypes = True
            except Exception:
                pass
            try:
                act.doNotNewChats = True
            except Exception:
                pass

            class PickerDelegate(dynamic_proxy(DelCls)):
                def didSelectChats(s_self, dids, flags):
                    try:
                        ids = []
                        if dids is not None:
                            try:
                                it = dids.iterator()
                                while it.hasNext():
                                    ids.append(int(it.next()))
                            except Exception:
                                for i in range(dids.size()):
                                    try:
                                        ids.append(int(dids.get(i)))
                                    except Exception:
                                        pass
                        if ids:
                            def save_and_notify():
                                current_exceptions = _get_account_exceptions(plugin, account)
                                added = 0
                                for did in ids:
                                    if did != 0 and did not in current_exceptions:
                                        current_exceptions.add(did)
                                        added += 1
                                if added > 0:
                                    _save_account_exceptions(plugin, account, current_exceptions)
                                    BulletinHelper.show_info(L.g("exceptions_added", added))
                                else:
                                    BulletinHelper.show_info(L.g("no_new_exceptions"))
                            run_on_ui_thread(save_and_notify)
                    except Exception as e:
                        plugin.log("archiver: didSelectChats error: %s" % repr(e))

            act.setDelegate(PickerDelegate())
            frag.presentFragment(act)
        except Exception as e:
            plugin.log("archiver: _open_exceptions_picker error: %s" % repr(e))
            plugin.log(traceback.format_exc())

    run_on_ui_thread(_ui)


def _create_exceptions_sub_fragment(plugin, account):
    def factory():
        mc = MessagesController.getInstance(account)
        exceptions = _get_account_exceptions(plugin, account)
        items = []

        items.append(
            Text(
                text=L.g("add_exceptions"),
                subtext=L.g("add_exceptions_sub"),
                icon="msg_add",
                on_click=lambda *args: _open_exceptions_picker(plugin, account, *args),
            )
        )
        items.append(Divider())

        items.append(Header(text=L.g("exceptions_list_header", len(exceptions))))

        if not exceptions:
            items.append(
                Text(
                    text=L.g("no_exceptions"),
                    subtext=L.g("no_exceptions_sub"),
                    icon="msg_info",
                )
            )
        else:
            sorted_exceptions = sorted(list(exceptions))
            for did in sorted_exceptions:
                title, icon, sub = _get_dialog_info(did, mc)

                def make_on_click(cur_did, cur_title):
                    def on_click(*args):
                        def show_dialog():
                            activity = _activity()
                            if activity is None:
                                return
                            b = AlertDialogBuilder(activity)
                            b.set_title(L.g("remove_exception_title"))
                            b.set_message(L.g("remove_exception_confirm", cur_title))

                            def do_remove(d, w):
                                d.dismiss()
                                cur_set = _get_account_exceptions(plugin, account)
                                if cur_did in cur_set:
                                    cur_set.remove(cur_did)
                                    _save_account_exceptions(plugin, account, cur_set)
                                    BulletinHelper.show_info(L.g("exception_removed"))

                            b.set_positive_button(L.g("remove"), do_remove)
                            b.set_negative_button(L.g("cancel"), lambda d, w: d.dismiss())
                            b.show()

                        run_on_ui_thread(show_dialog)
                    return on_click

                items.append(
                    Text(
                        text=title,
                        subtext=sub,
                        icon=icon,
                        on_click=make_on_click(did, title),
                    )
                )

            items.append(Divider())

            def on_clear_all(*args):
                def show_clear_dialog():
                    activity = _activity()
                    if activity is None:
                        return
                    b = AlertDialogBuilder(activity)
                    b.set_title(L.g("clear_all_confirm_title"))
                    b.set_message(L.g("clear_all_confirm_msg"))

                    def do_clear(d, w):
                        d.dismiss()
                        _save_account_exceptions(plugin, account, set())
                        BulletinHelper.show_info(L.g("exceptions_cleared"))

                    b.set_positive_button(L.g("clear"), do_clear)
                    b.set_negative_button(L.g("cancel"), lambda d, w: d.dismiss())
                    b.show()

                run_on_ui_thread(show_clear_dialog)

            items.append(
                Text(
                    text=L.g("clear_all_exceptions"),
                    subtext=L.g("clear_all_confirm_msg"),
                    icon="msg_delete",
                    red=True,
                    on_click=on_clear_all,
                )
            )

        return items

    return factory


class _NewDialogHook(MethodHook):
    def __init__(self, plugin):
        MethodHook.__init__(self)
        self._plugin = plugin

    def after_hooked_method(self, param):
        plugin = self._plugin
        try:
            mc = param.thisObject
            if mc is not None:
                account = int(getattr(mc, "currentAccount", UserConfig.selectedAccount))
            else:
                account = int(UserConfig.selectedAccount)
                mc = MessagesController.getInstance(account)

            if mc is None:
                return

            selected = _selected_types_cache.get(account)
            if selected is None:
                selected = set(_get_selected_types(plugin, account))
                _selected_types_cache[account] = selected
            if not selected:
                return

            exceptions = _exceptions_cache.get(account)
            if exceptions is None:
                exceptions = set(_get_account_exceptions(plugin, account))
                _exceptions_cache[account] = exceptions

            # Fast path: updateInterfaceWithMessages(long dialogId, ArrayList<MessageObject>, int)
            did_arg = 0
            if param.args and len(param.args) > 0 and param.args[0] is not None:
                try:
                    did_arg = int(param.args[0])
                except Exception:
                    did_arg = 0

            seen_dids = set()
            if did_arg != 0:
                seen_dids.add(did_arg)
            else:
                messages = param.args[1] if param.args and len(param.args) > 1 else None
                if messages is None:
                    return
                for i in range(messages.size()):
                    msg_obj = messages.get(i)
                    if msg_obj is None:
                        continue
                    try:
                        d = int(msg_obj.getDialogId())
                        if d != 0:
                            seen_dids.add(d)
                    except Exception:
                        continue

            dialog_ids_to_archive = []
            for did in seen_dids:
                if did == 0 or did in exceptions:
                    continue
                dialog = mc.dialogs_dict.get(jlong(did))
                if dialog is None or int(getattr(dialog, "folder_id", 0)) == 1:
                    continue
                if _get_dialog_type(did, mc) in selected:
                    dialog_ids_to_archive.append(did)

            if dialog_ids_to_archive:
                _archive_dialogs(dialog_ids_to_archive, account, mc, plugin)

        except Exception as e:
            plugin.log("archiver: hook error: %s" % repr(e))



# ============================================================
# MaxExteraPlugins Shared Author & Channel Subscription Module
# ============================================================

# ============================================================
# MaxExteraPlugins Shared Author & Channel Subscription Module
# ============================================================

# ============================================================
# MaxExteraPlugins Shared Author & Channel Subscription Module
# ============================================================
class AuthorChannelHelper:
    CONFIG_URL = "https://raw.githubusercontent.com/MaxExteraPlugins/config/main/links.json"

    DEFAULT_LINKS = {
        "channel_username": "MaxExteraPlugins",
        "channel_url": "https://t.me/MaxExteraPlugins",
        "header": {"ru": "MaxExteraPlugins", "en": "MaxExteraPlugins"},
        "buttons": [
            {"title": {"ru": "Канал автора", "en": "Author's Channel"}, "icon": "msg_channel", "url": "https://t.me/MaxExteraPlugins"},
            {"title": {"ru": "Поддержать автора", "en": "Support author"}, "icon": "msg_share", "url": "https://t.me/itNotMax"},
            {"title": {"ru": "Сообщить о баге", "en": "Report a bug"}, "icon": "msg_help", "url": "https://t.me/itNotMax"}
        ]
    }

    _TEXTS = {
        "install_card_title": {"ru": "Подпишитесь на канал", "en": "Subscribe to channel"},
        "install_card_msg": {
            "ru": (
                "Мы делаем плагины бесплатными и доступными для всех: пожалуйста, "
                "поддержите нас подпиской на официальный канал @MaxExteraPlugins.\n\n"
                "Там публикуются обновления, важные новости и анонсы новых плагинов."
            ),
            "en": (
                "We keep our plugins free and accessible for everyone: please "
                "support us by subscribing to our official channel @MaxExteraPlugins.\n\n"
                "Updates, news, and new plugin announcements are published there."
            )
        },
        "open_channel_btn": {"ru": "Перейти на канал", "en": "Open channel"},
        "remind_later_btn": {"ru": "Напомнить позже", "en": "Remind later"},
        "never_show_btn": {"ru": "Больше не показывать", "en": "Don't show again"},
        "sub_thank_you": {"ru": "Спасибо за подписку на наш канал!", "en": "Thank you for subscribing to our channel!"},
        "settings_channel": {"ru": "Канал автора", "en": "Author's Channel"},
        "settings_donate": {"ru": "Поддержать автора", "en": "Support author"},
        "settings_bug_report": {"ru": "Сообщить о баге", "en": "Report a bug"}
    }

    @classmethod
    def is_ru(cls) -> bool:
        try:
            from org.telegram.messenger import LocaleController
            lang = str(LocaleController.getInstance().getCurrentLocale().getLanguage() or "").lower()
            return lang in ("ru", "be", "uk", "kk")
        except Exception:
            return True

    @classmethod
    def tr(cls, key: str) -> str:
        entry = cls._TEXTS.get(key, {})
        return entry.get("ru" if cls.is_ru() else "en", entry.get("en", key))

    def __init__(self, plugin, icon_sticker=None):
        self.plugin = plugin
        self.icon_sticker = icon_sticker or getattr(plugin, "__icon__", "MaxExteraPluginsStickers/1")
        self._stopped = False
        self._active_dialog = None

    def on_load(self):
        self._stopped = False
        self._active_dialog = None
        self._load_remote_links_async()
        self._check_initial_subscription_flow()

    def on_event(self, event_type):
        try:
            if self._stopped or self.plugin.get_setting("was_subscribed", False):
                return
            name = str(event_type).upper()
            if name.endswith("START") or name.endswith("RESUME"):
                def _bg_check():
                    try:
                        if self._stopped or self.plugin.get_setting("was_subscribed", False):
                            return
                        if self.is_subscribed():
                            def _ui_done():
                                if self._stopped:
                                    return
                                self.plugin.set_setting("was_subscribed", True)
                                self._dismiss_active_dialog()
                                self._notify_subscribed()
                            from android_utils import run_on_ui_thread
                            run_on_ui_thread(_ui_done)
                    except Exception:
                        pass
                from client_utils import run_on_queue, EXTERNAL_NETWORK_QUEUE
                run_on_queue(_bg_check, EXTERNAL_NETWORK_QUEUE)
        except Exception:
            pass

    def on_unload(self):
        self._stopped = True
        self._dismiss_active_dialog()

    def is_allowed(self) -> bool:
        return True

    def _get_links(self) -> dict:
        raw = self.plugin.get_setting("remote_links_cache", None)
        if raw:
            try:
                import json
                data = json.loads(raw)
                if isinstance(data, dict): return data
            except Exception:
                pass
        return self.DEFAULT_LINKS

    def _load_remote_links_async(self):
        def worker():
            try:
                if self._stopped:
                    return
                import time, urllib.request, json
                now = int(time.time())
                last_ts = int(self.plugin.get_setting("remote_links_cache_ts", 0) or 0)
                if now - last_ts < 21600 and self.plugin.get_setting("remote_links_cache", None):
                    if not int(self.plugin.get_setting("resolved_channel_id", 0) or 0):
                        links = self._get_links()
                        self._resolve_channel_in_telegram(links.get("channel_username", "MaxExteraPlugins"))
                    return
                req = urllib.request.Request(self.CONFIG_URL, headers={"User-Agent": "MaxExteraPlugins"})
                with urllib.request.urlopen(req, timeout=4) as resp:
                    if resp.status == 200 and not self._stopped:
                        data = json.loads(resp.read().decode("utf-8"))
                        if isinstance(data, dict):
                            self.plugin.set_setting("remote_links_cache", json.dumps(data))
                            self.plugin.set_setting("remote_links_cache_ts", now)
                            self._resolve_channel_in_telegram(data.get("channel_username", "MaxExteraPlugins"))
            except Exception:
                pass
        from client_utils import run_on_queue, EXTERNAL_NETWORK_QUEUE
        run_on_queue(worker, EXTERNAL_NETWORK_QUEUE)

    def _open_url(self, url: str, view=None):
        try:
            from org.telegram.messenger.browser import Browser
            from org.telegram.messenger import ApplicationLoader
            from client_utils import get_last_fragment
            ctx = None
            if view is not None:
                ctx = view.getContext()
            if ctx is None:
                frag = get_last_fragment()
                if frag is not None:
                    ctx = frag.getParentActivity()
            if ctx is None:
                ctx = ApplicationLoader.applicationContext
            Browser.openUrl(ctx, url)
        except Exception:
            pass

    def _resolve_channel_in_telegram(self, username: str):
        try:
            from org.telegram.messenger import UserConfig, MessagesController
            from org.telegram.tgnet import TLRPC, ConnectionsManager
            from client_utils import RequestCallback
            clean_user = str(username or "").lstrip("@")
            if not clean_user:
                return
            acc = int(UserConfig.selectedAccount)
            mc = MessagesController.getInstance(acc)
            if not mc: return
            req = TLRPC.TL_contacts_resolveUsername()
            req.username = clean_user
            helper_ref = self
            def _on_resolved(response, error):
                try:
                    if helper_ref._stopped or error is not None or response is None:
                        return
                    chats = getattr(response, "chats", None)
                    if chats is not None and chats.size() > 0:
                        try:
                            MessagesController.getInstance(acc).putChats(chats, False)
                        except Exception:
                            pass
                        c = chats.get(0)
                        cid = getattr(c, "id", 0)
                        if cid > 0:
                            helper_ref.plugin.set_setting("resolved_channel_id", int(cid))
                except Exception:
                    pass
            ConnectionsManager.getInstance(acc).sendRequest(req, RequestCallback(_on_resolved, acc))
        except Exception:
            pass

    def is_subscribed(self) -> bool:
        try:
            from org.telegram.messenger import UserConfig, MessagesController, MessagesStorage
            from java.lang import Long as JLong
            links = self._get_links()
            target = str(links.get("channel_username", "MaxExteraPlugins") or "MaxExteraPlugins").lower().lstrip("@")
            saved_cid = int(self.plugin.get_setting("resolved_channel_id", 0) or 0)

            for acc in range(UserConfig.MAX_ACCOUNT_COUNT):
                try:
                    uconf = UserConfig.getInstance(acc)
                    if not uconf.isClientActivated():
                        continue

                    mc = MessagesController.getInstance(acc)
                    storage = MessagesStorage.getInstance(acc)

                    # 1. In-memory check by resolved_channel_id
                    if saved_cid and mc is not None:
                        try:
                            c = mc.getChat(JLong(saved_cid))
                            if c is not None:
                                left = bool(getattr(c, "left", True))
                                kicked = bool(getattr(c, "kicked", False))
                                if not left and not kicked:
                                    return True
                        except Exception:
                            pass

                    # 2. In-memory check by username
                    if mc is not None:
                        try:
                            chat = mc.getUserOrChat(target)
                            if chat is not None:
                                cid = int(getattr(chat, "id", 0) or 0)
                                if cid and not saved_cid:
                                    saved_cid = cid
                                    self.plugin.set_setting("resolved_channel_id", cid)
                                left = bool(getattr(chat, "left", True))
                                kicked = bool(getattr(chat, "kicked", False))
                                if not left and not kicked:
                                    return True
                        except Exception:
                            pass

                    # 3. In-memory dialogs check
                    if mc is not None:
                        try:
                            dialog_lists = []
                            d_chan = getattr(mc, "dialogsChannelsOnly", None)
                            if d_chan is not None and d_chan.size() > 0:
                                dialog_lists.append(d_chan)
                            d_all = mc.getAllDialogs() if hasattr(mc, "getAllDialogs") else getattr(mc, "allDialogs", None)
                            if d_all is not None and d_all.size() > 0:
                                dialog_lists.append(d_all)

                            for d_list in dialog_lists:
                                limit = min(d_list.size(), 300)
                                for i in range(limit):
                                    d = d_list.get(i)
                                    did = getattr(d, "id", 0)
                                    if did < 0:
                                        cid = -did
                                        if saved_cid and cid == saved_cid:
                                            c = mc.getChat(JLong(cid))
                                            if c is not None:
                                                left = bool(getattr(c, "left", True))
                                                kicked = bool(getattr(c, "kicked", False))
                                                if not left and not kicked:
                                                    return True
                                        else:
                                            c = mc.getChat(JLong(cid))
                                            if c is not None:
                                                uname = str(getattr(c, "username", "") or "").lower()
                                                if uname == target:
                                                    if not saved_cid:
                                                        saved_cid = cid
                                                        self.plugin.set_setting("resolved_channel_id", cid)
                                                    left = bool(getattr(c, "left", True))
                                                    kicked = bool(getattr(c, "kicked", False))
                                                    if not left and not kicked:
                                                        return True
                        except Exception:
                            pass

                    # 4. Storage check (SQLite on disk)
                    if storage is not None:
                        if saved_cid:
                            try:
                                if storage.containsLocalDialog(JLong(-saved_cid)):
                                    c_sync = storage.getChatSync(JLong(saved_cid))
                                    if c_sync is not None:
                                        left = bool(getattr(c_sync, "left", True))
                                        kicked = bool(getattr(c_sync, "kicked", False))
                                        if not left and not kicked:
                                            return True
                                    else:
                                        return True
                            except Exception:
                                pass

                        try:
                            db = storage.getDatabase()
                            if db is not None:
                                if saved_cid:
                                    try:
                                        cur = db.queryFinalized("SELECT did FROM dialogs WHERE did = ?", [JLong(-saved_cid)])
                                        if cur is not None:
                                            has_row = bool(cur.next())
                                            cur.dispose()
                                            if has_row:
                                                return True
                                    except Exception:
                                        pass

                                pass
                        except Exception:
                            pass
                except Exception:
                    pass
        except Exception:
            pass
        return False

    def prepend_settings(self, original_items=None) -> list:
        from ui.settings import Header, Text, Divider

        if original_items and any(getattr(x, "text", "") == "MaxExteraPlugins" for x in original_items if type(x).__name__ == "Header"):
            return original_items

        links = self._get_links()
        buttons_config = links.get("buttons")

        author_items = []
        if isinstance(buttons_config, list):
            for btn in buttons_config:
                if not isinstance(btn, dict): continue
                raw_url = btn.get("url")
                if isinstance(raw_url, dict):
                    keys = [
                        getattr(self.plugin, "id", None),
                        globals().get("__id__", None),
                        globals().get("__name__", None),
                        self.plugin.__class__.__name__
                    ]
                    keys += [k.lower() for k in keys if isinstance(k, str)]
                    resolved_url = ""
                    for k in keys:
                        if k and k in raw_url:
                            resolved_url = str(raw_url[k] or "").strip()
                            if resolved_url:
                                break
                    url = resolved_url
                elif isinstance(raw_url, str):
                    url = raw_url.strip()
                else:
                    url = ""

                if not url: continue

                title_data = btn.get("title")
                if isinstance(title_data, dict):
                    title = title_data.get("ru" if self.is_ru() else "en") or title_data.get("en") or title_data.get("ru") or ""
                elif isinstance(title_data, str) and title_data:
                    title = title_data
                else:
                    title = btn.get("title_ru" if self.is_ru() else "title_en") or btn.get("title_ru") or btn.get("title_en") or ""

                if not title: continue
                icon = str(btn.get("icon") or "msg_channel").strip()

                def make_click(u):
                    return lambda v=None: self._open_url(u, v)

                author_items.append(Text(text=title, icon=icon, on_click=make_click(url)))
        else:
            for k, text_key, icon_name in [
                ("channel_url", "settings_channel", "msg_channel"),
                ("donate_url", "settings_donate", "msg_share"),
                ("bug_report_url", "settings_bug_report", "msg_help")
            ]:
                u = str(links.get(k) or "").strip()
                if u:
                    author_items.append(Text(text=self.tr(text_key), icon=icon_name, on_click=lambda v=None, target_u=u: self._open_url(target_u, v)))

        res = []
        if author_items:
            hdr = links.get("header") or "MaxExteraPlugins"
            if isinstance(hdr, dict):
                hdr_text = hdr.get("ru" if self.is_ru() else "en") or hdr.get("ru") or hdr.get("en") or "MaxExteraPlugins"
            else:
                hdr_text = str(hdr)
            res.append(Header(text=hdr_text))
            res.extend(author_items)
            res.append(Divider())

        if original_items:
            res.extend(original_items)
        return res

    def _dismiss_active_dialog(self):
        try:
            if self._active_dialog is not None:
                self._active_dialog.dismiss()
        except Exception:
            pass
        self._active_dialog = None

    def _is_dialog_active(self) -> bool:
        try:
            if self._active_dialog is not None:
                dlg = self._active_dialog.get_dialog() if hasattr(self._active_dialog, "get_dialog") else self._active_dialog
                return bool(dlg is not None and dlg.isShowing())
        except Exception:
            pass
        return False

    def _notify_subscribed(self):
        try:
            from ui.bulletin import BulletinHelper
            BulletinHelper.show_success(self.tr("sub_thank_you"))
        except Exception:
            pass

    def _check_initial_subscription_flow(self):
        def flow():
            try:
                if self._stopped or self.plugin.get_setting("never_show_sub_prompt", False):
                    return

                current_ver = str(getattr(self.plugin, "__version__", globals().get("__version__", "1.0.0")) or "1.0.0")
                last_prompted_ver = self.plugin.get_setting("last_prompted_version", None)

                # Only show on install (last_prompted_ver is None) or update (last_prompted_ver != current_ver)
                if last_prompted_ver is not None and str(last_prompted_ver) == current_ver:
                    return

                if self.is_subscribed():
                    self.plugin.set_setting("last_prompted_version", current_ver)
                    self.plugin.set_setting("was_subscribed", True)
                    return

                if not self._stopped:
                    self._show_subscription_prompt(current_ver)
            except Exception:
                pass
        from client_utils import run_on_queue, EXTERNAL_NETWORK_QUEUE
        run_on_queue(flow, EXTERNAL_NETWORK_QUEUE, 1500)

    def _create_card_content(self, act, title_text, message_text):
        try:
            from android.widget import LinearLayout, TextView, ImageView
            from android.view import Gravity
            from org.telegram.messenger import AndroidUtilities
            from org.telegram.ui.ActionBar import Theme

            dp = AndroidUtilities.dp

            layout = LinearLayout(act)
            layout.setOrientation(LinearLayout.VERTICAL)
            layout.setGravity(Gravity.CENTER_HORIZONTAL)
            layout.setPadding(dp(24), dp(20), dp(24), dp(10))

            sticker_drawable = None
            if self.icon_sticker:
                try:
                    import client_utils as _cu
                    _csd_fn = getattr(_cu, "create_sticker_drawable", None)
                    if callable(_csd_fn):
                        sticker_drawable = _csd_fn(self.icon_sticker, dp(120), dp(120))
                except Exception:
                    pass

            if sticker_drawable is not None:
                iv = ImageView(act)
                iv.setImageDrawable(sticker_drawable)
                lp_iv = LinearLayout.LayoutParams(dp(120), dp(120))
                lp_iv.gravity = Gravity.CENTER_HORIZONTAL
                lp_iv.bottomMargin = dp(14)
                layout.addView(iv, lp_iv)

            if title_text:
                tt = TextView(act)
                tt.setText(title_text)
                tt.setTextSize(19.0)
                tt.setTypeface(AndroidUtilities.bold())
                tt.setTextColor(Theme.getColor(Theme.key_dialogTextBlack))
                tt.setGravity(Gravity.CENTER_HORIZONTAL)
                lp_t = LinearLayout.LayoutParams(-1, -2)
                lp_t.bottomMargin = dp(8)
                layout.addView(tt, lp_t)

            if message_text:
                mt = TextView(act)
                mt.setText(message_text)
                mt.setTextSize(15.0)
                mt.setTextColor(Theme.getColor(Theme.key_dialogTextBlack))
                mt.setLineSpacing(float(dp(3)), 1.0)
                mt.setGravity(Gravity.CENTER_HORIZONTAL)
                lp_m = LinearLayout.LayoutParams(-1, -2)
                mt.setLayoutParams(lp_m)
                layout.addView(mt)

            return layout
        except Exception:
            return None

    def _show_subscription_prompt(self, current_ver: str):
        def show():
            try:
                if self._stopped or self._is_dialog_active(): return
                from client_utils import get_last_fragment
                frag = get_last_fragment()
                if not frag: return
                act = frag.getParentActivity()
                if not act: return

                links = self._get_links()
                url = links.get("channel_url", "https://t.me/MaxExteraPlugins")

                from ui.alert import AlertDialogBuilder
                b = AlertDialogBuilder(act)
                content = self._create_card_content(act, self.tr("install_card_title"), self.tr("install_card_msg"))
                if content is not None:
                    b.set_view(content)
                else:
                    b.set_title(self.tr("install_card_title"))
                    b.set_message(self.tr("install_card_msg"))

                def on_open_channel(dialog, which):
                    self._dismiss_active_dialog()
                    self.plugin.set_setting("last_prompted_version", current_ver)
                    self._open_url(url)

                def on_remind_later(dialog, which):
                    self._dismiss_active_dialog()
                    self.plugin.set_setting("last_prompted_version", current_ver)

                def on_never_show(dialog, which):
                    self._dismiss_active_dialog()
                    self.plugin.set_setting("never_show_sub_prompt", True)
                    self.plugin.set_setting("last_prompted_version", current_ver)

                b.set_positive_button(self.tr("open_channel_btn"), on_open_channel)
                b.set_neutral_button(self.tr("remind_later_btn"), on_remind_later)
                b.set_negative_button(self.tr("never_show_btn"), on_never_show)

                def on_dismiss(builder):
                    self.plugin.set_setting("last_prompted_version", current_ver)
                try:
                    b.set_on_dismiss_listener(on_dismiss)
                except Exception:
                    pass

                self._active_dialog = b.show()
                self.plugin.set_setting("last_prompted_version", current_ver)
            except Exception:
                pass
        from android_utils import run_on_ui_thread
        run_on_ui_thread(show)

class Archiver(BasePlugin):

    def on_plugin_load(self):
        self._author_helper = AuthorChannelHelper(self, icon_sticker=__icon__)
        self._author_helper.on_load()
        global _plugin_ref
        _plugin_ref = self
        self.log("archiver: plugin loaded")
        self._install_hooks()

    def on_app_event(self, event_type):
        if hasattr(self, '_author_helper'):
            self._author_helper.on_event(event_type)

    def on_plugin_unload(self):
        if hasattr(self, '_author_helper'):
            self._author_helper.on_unload()
        global _plugin_ref
        _plugin_ref = None

    def _install_hooks(self):
        try:
            mc_cls = find_class("org.telegram.messenger.MessagesController")
            if mc_cls is None:
                self.log("archiver: MessagesController class not found")
                return

            hook = _NewDialogHook(self)

            for m in mc_cls.getClass().getDeclaredMethods():
                if str(m.getName()) == "updateInterfaceWithMessages":
                    try:
                        m.setAccessible(True)
                    except Exception:
                        pass
                    ref = self.hook_method(m, hook)
                    if ref is not None:
                        self.log("archiver: hooked updateInterfaceWithMessages")
                    break
        except Exception as e:
            self.log("archiver: hook install error: %s" % repr(e))

    def create_settings(self):
        try:
            items = self._inner_create_settings()
        except Exception:
            items = []
        if hasattr(self, '_author_helper'):
            return self._author_helper.prepend_settings(items)
        return items

    def _inner_create_settings(self):
        me = self
        acc = int(UserConfig.selectedAccount)
        acc_title = _get_account_title(acc)
        exceptions = _get_account_exceptions(me, acc)

        def make_on_change(name):
            def on_change(value):
                _on_switch_changed(me, name, value, acc)
            return on_change

        items = [
            Header(text=L.g("current_account", acc_title)),
            Divider(text=L.g("account_hint")),
            Header(text=L.g("header_chat_types")),
            Switch(
                key=_acc_key(SETTING_PRIVATE, acc),
                text=L.g("setting_private"),
                default=_get_account_setting(me, SETTING_PRIVATE, acc, False),
                subtext=L.g("setting_private_sub"),
                on_change=make_on_change(SETTING_PRIVATE),
            ),
            Switch(
                key=_acc_key(SETTING_BOTS, acc),
                text=L.g("setting_bots"),
                default=_get_account_setting(me, SETTING_BOTS, acc, False),
                subtext=L.g("setting_bots_sub"),
                on_change=make_on_change(SETTING_BOTS),
            ),
            Switch(
                key=_acc_key(SETTING_GROUPS, acc),
                text=L.g("setting_groups"),
                default=_get_account_setting(me, SETTING_GROUPS, acc, False),
                subtext=L.g("setting_groups_sub"),
                on_change=make_on_change(SETTING_GROUPS),
            ),
            Switch(
                key=_acc_key(SETTING_SUPERGROUPS, acc),
                text=L.g("setting_supergroups"),
                default=_get_account_setting(me, SETTING_SUPERGROUPS, acc, False),
                subtext=L.g("setting_supergroups_sub"),
                on_change=make_on_change(SETTING_SUPERGROUPS),
            ),
            Switch(
                key=_acc_key(SETTING_CHANNELS, acc),
                text=L.g("setting_channels"),
                default=_get_account_setting(me, SETTING_CHANNELS, acc, False),
                subtext=L.g("setting_channels_sub"),
                on_change=make_on_change(SETTING_CHANNELS),
            ),
            Divider(),
            Header(text=L.g("header_exceptions")),
            Text(
                text=L.g("add_exceptions"),
                subtext=L.g("add_exceptions_sub"),
                icon="msg_add",
                on_click=lambda *args: _open_exceptions_picker(me, acc, *args),
            ),
            Text(
                text=L.g("exceptions_title"),
                subtext=L.g("exceptions_sub", len(exceptions)),
                icon="msg_block2",
                create_sub_fragment=_create_exceptions_sub_fragment(me, acc),
            ),
        ]
        return items


# __DEX_BEGIN__
# PLACEHOLDER
# __DEX_END__
