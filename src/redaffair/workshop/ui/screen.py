from pathlib import Path
import json

from kivy.app import App
from kivy.clock import Clock
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.togglebutton import ToggleButton
from kivy.graphics import Color, Rectangle
from kivy.core.window import Window
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.widget import Widget

from ...layout import LayoutBlock, register, LAYOUT
from ...case import load_case, Case, Suspect, Victim, Location, InvestigationItem, CoercionRule, SpecialEvent, DialogueNode
from ...case.location_sets import LOCATION_SETS, rooms_for, tags_for, areas_for, objects_for, SPOT_TYPES, room_display
from ...case.cast import LEGACY, EXTENDED, draw_curses, RETIRED_AFTER_CLASSIC
from ..verifier import verify_gates, validate_import


from kivy.effects.dampedscroll import DampedScrollEffect


class _MicroSpring(DampedScrollEffect):
    edge_damping = 0.9
    spring_constant = 14.0
    min_overscroll = 0.1

    def on_value(self, *args):
        scroll_min, scroll_max = self.min, self.max
        if scroll_min > scroll_max:
            scroll_min, scroll_max = scroll_max, scroll_min
        limit = 8.0
        v = self.value
        if v < scroll_min - limit:
            self.value = scroll_min - limit
            return
        if v > scroll_max + limit:
            self.value = scroll_max + limit
            return
        if v < scroll_min:
            self.overscroll = v - scroll_min
        elif v > scroll_max:
            self.overscroll = v - scroll_max
        else:
            self.overscroll = 0
        self.scroll = self.value


def _scroll_view(*args, **kwargs):
    kwargs.setdefault('effect_cls', _MicroSpring)
    kwargs.setdefault('scroll_type', ['bars', 'content'])
    kwargs.setdefault('bar_width', 18)
    kwargs.setdefault('bar_color', (1.0, 0.30, 0.12, 0.9))
    kwargs.setdefault('bar_inactive_color', (0.62, 0.22, 0.12, 0.45))
    kwargs.setdefault('bar_margin', 2)
    return ScrollView(*args, **kwargs)


class _StableInput(TextInput):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bind(text=self._pin_scroll, size=self._pin_scroll, cursor=self._pin_scroll)

    def _pin_scroll(self, *args):
        try:
            if not self.multiline or self.minimum_height <= self.height:
                if self.scroll_y:
                    self.scroll_y = 0
        except Exception:
            pass


FONT_PATH = str(Path(__file__).resolve().parents[2] / 'fonts' / 'veteran_typewriter.ttf')


def _font():
    return FONT_PATH if Path(FONT_PATH).exists() else 'Roboto'

def _cap(text, size='14sp', color=(1, 0, 0, 1)):
    lbl = Label(text=text, font_name=_font(), font_size=size, color=color,
                halign='left', valign='middle', size_hint_y=None, height=26)
    lbl.bind(width=lambda inst, w: setattr(inst, 'text_size', (max(10, w), None)))
    lbl.bind(texture_size=lambda inst, ts: setattr(inst, 'height', max(26, ts[1] + 4)))
    return lbl


def _make_header(title, on_add, height=60):
    header = FloatLayout(size_hint_y=None, height=height)
    lbl = Label(text=title, font_name=_font(), font_size='14sp', color=(1, 0, 0, 1),
                halign='center', valign='middle')
    lbl.size_hint = (1, 1)
    lbl.pos_hint = {'x': 0, 'y': 0}
    lbl.bind(size=lambda inst, size: setattr(inst, 'text_size', (size[0], size[1])))
    header.add_widget(lbl)
    add_btn = Button(text='[+]', font_name=_font(), font_size='15sp',
                     size_hint=(None, None), size=(44, 44),
                     pos_hint={'right': 1, 'center_y': 0.5},
                     background_color=(0.2, 0, 0, 1), color=(1, 1, 1, 1))
    add_btn.bind(on_press=on_add)
    header.add_widget(add_btn)
    return header


def _top_gap():
    try:
        return int(Window.height * 0.03)
    except Exception:
        return 24

POOL = {}
POOL.update(LEGACY)
POOL.update(EXTENDED)
POOL_ENTRIES = sorted(((k, v) for k, v in POOL.items()), key=lambda kv: kv[1].get('name', ''))


def _pool_entries():
    retired = set()
    try:
        app = App.get_running_app()
        if app is not None and (Path(app.user_data_dir) / 'classic_completed').exists():
            retired = set(RETIRED_AFTER_CLASSIC)
    except Exception:
        pass
    return [(k, v) for k, v in POOL_ENTRIES if k not in retired]


def sync_cast_room(case, key, room):
    room = (room or '').strip()
    if room and room not in case.locations:
        case.locations[room] = Location(desc='')
    for rname, loc in case.locations.items():
        if rname != room and key in loc.suspects:
            loc.suspects.remove(key)
    if room and key not in case.locations[room].suspects:
        case.locations[room].suspects.append(key)


class WorkshopScreen(Screen):
    EXTRA_BLOCKS = {
        'home': [('info', (0.02, 0.28, 0.94, 0.55)),
                 ('verify_save', (0.02, 0.02, 0.55, 0.22))],
        'evidence': [('header', (0.02, 0.76, 0.30, 0.10))],
        'coercion': [('header', (0.02, 0.76, 0.30, 0.10))],
        'dialogue': [('header', (0.02, 0.76, 0.30, 0.10))],
        'events': [('header', (0.02, 0.76, 0.30, 0.10))],
        'verify': [('actions', (0.08, 0.02, 0.84, 0.20))],
        'import': [('actions', (0.02, 0.02, 0.94, 0.34))],
        'notepad': [('notepad_title', (0.05, 0.76, 0.90, 0.10)),
                    ('clues', (0.05, 0.42, 0.90, 0.32)),
                    ('evidence', (0.05, 0.02, 0.90, 0.38))],
    }

    SECTIONS = [
        ('home', 'HOME'),
        ('cast', 'CAST'),
        ('relationships', 'RELATIONSHIPS'),
        ('location', 'LOCATION'),
        ('evidence', 'EVIDENCE'),
        ('coercion', 'COERCION'),
        ('dialogue', 'DIALOGUE'),
        ('events', 'EVENTS'),
        ('meta', 'META'),
        ('verify', 'VERIFY'),
        ('import', 'IMPORT'),
        ('notepad', 'NOTEPAD'),
    ]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._font = _font()
        self.case = self._load_or_create_case()
        self.auto_save_enabled = True
        self.auto_save_timer = Clock.schedule_interval(self._auto_save, 120)

        root = FloatLayout(size_hint=(1, 1))
        with root.canvas.before:
            self.bg_color = Color(0, 0, 0, 0.24)
            self.bg_rect = Rectangle(size=root.size, pos=root.pos)
        root.bind(size=self._update_bg, pos=self._update_bg)

        rail = BoxLayout(orientation='vertical', size_hint_x=None, width=250,
                         padding=[12, 18], spacing=4)
        self.rail = rail
        with rail.canvas.before:
            Color(0.04, 0.04, 0.04, 0.86)
            self.rail_bg = Rectangle(size=rail.size, pos=rail.pos)
        rail.bind(size=self._update_rail_bg, pos=self._update_rail_bg)

        title = Label(text='WORKSHOP', font_name=self._font, font_size='22sp',
                      color=(1, 0, 0, 1), size_hint_y=None, height=60,
                      padding=[5, 0, 0, 0])
        rail.add_widget(title)

        back = Button(text='MENU', font_name=self._font, font_size='15sp',
                      background_color=(0.2, 0, 0, 1), color=(1, 1, 1, 1),
                      size_hint_y=None, height=48)
        back.bind(on_press=self._go_menu)
        rail.add_widget(back)

        for key, label_text in self.SECTIONS:
            btn = Button(text=label_text, font_name=self._font, font_size='15sp',
                         background_color=(0.1, 0.1, 0.1, 1),
                         color=(0.95, 0.93, 0.86, 1),
                         size_hint_y=None, height=54)
            btn.bind(on_press=lambda inst, k=key: self._show_section(k))
            rail.add_widget(btn)

        self.content = BoxLayout(orientation='vertical', padding=[24, 80 + _top_gap(), 24, 18], spacing=10)

        W = max(1.0, float(Window.width or 1))
        rail_frac = max(0.05, min(0.9, 250.0 / W))
        self.rail_block = LayoutBlock('workshop', 'rail',
                                      {'x': 0.0736, 'y': 0.0276, 'w': rail_frac, 'h': 1.0, 's': 1.0})
        self.rail_block.set_content(rail)
        self.section_block = LayoutBlock('workshop.home', 'section',
                                         {'x': rail_frac, 'y': 0.0, 'w': 1.0 - rail_frac,
                                          'h': 1.0, 's': 1.0})
        self.section_block.set_content(self.content)
        host = FloatLayout(size_hint=(1, 1))
        host.add_widget(self.section_block)
        host.add_widget(self.rail_block)
        self.block_layer = FloatLayout(size_hint=(1, 1))
        host.add_widget(self.block_layer)
        self._extra_blocks = []
        root.add_widget(host)
        self.add_widget(root)

        register('workshop', 'rail', self.rail_block)
        for key, _label_text in self.SECTIONS:
            page = 'workshop.' + key
            register(page, 'rail', self.rail_block)
            register(page, 'section', self.section_block)

        self._show_section('home')

    def _update_bg(self, instance, value):
        self.bg_rect.size = instance.size
        self.bg_rect.pos = instance.pos

    def _update_rail_bg(self, instance, value):
        self.rail_bg.size = instance.size
        self.rail_bg.pos = instance.pos

    def on_enter(self):
        app = App.get_running_app()
        if getattr(app, 'layout_edit_mode', False):
            return
        flag = Path(app.user_data_dir) / 'tutorial_seen'
        if flag.exists():
            return
        from kivy.uix.popup import Popup
        box = BoxLayout(orientation='vertical', padding=20, spacing=12)
        lbl = Label(text='Welcome to the Case Workshop.\n\nUse the left rail to switch sections.\nVerify passes the six gates before you can publish.', font_size='15sp', halign='center', valign='middle')
        lbl.bind(size=lambda i, s: setattr(i, 'text_size', (s[0], None)))
        box.add_widget(lbl)
        skip = Button(text='SKIP', font_size='18sp', size_hint_y=None, height=60)
        gotit = Button(text='GOT IT', font_size='18sp', size_hint_y=None, height=60)
        popup = Popup(title='Tutorial', content=box, size_hint=(0.85, 0.6))
        def close(*a):
            try:
                flag.write_text('1')
            except Exception:
                pass
            popup.dismiss()
        skip.bind(on_press=close)
        gotit.bind(on_press=close)
        box.add_widget(skip)
        box.add_widget(gotit)
        popup.open()

    def _load_or_create_case(self):
        app = App.get_running_app()
        path = Path(app.user_data_dir) / 'drafts' / 'workshop_draft.json'
        if path.exists():
            try:
                return Case.from_dict(json.loads(path.read_text()))
            except Exception:
                pass
        return Case(case_id='Draft-001', title='Custom Case')

    def _save_draft(self):
        app = App.get_running_app()
        draft_dir = Path(app.user_data_dir) / 'drafts'
        draft_dir.mkdir(parents=True, exist_ok=True)
        path = draft_dir / 'workshop_draft.json'
        try:
            path.write_text(json.dumps(self.case.to_dict(), indent=2))
        except Exception:
            pass

    def _auto_save(self, dt):
        if self.auto_save_enabled:
            self._save_draft()

    def _extra_default(self, section, bid):
        frac = None
        for k, f in self.EXTRA_BLOCKS.get(section, []):
            if k == bid:
                frac = f
                break
        if frac is None:
            return None
        sr = self.section_block.default
        rx, ry, rw, rh = frac
        return {'x': sr['x'] + rx * sr['w'],
                'y': sr['y'] + ry * sr['h'],
                'w': max(0.03, rw * sr['w']),
                'h': max(0.03, rh * sr['h']),
                's': 1.0}

    def extra_blocks_export(self):
        out = []
        for key, specs in self.EXTRA_BLOCKS.items():
            page = 'workshop.' + key
            for bid, _frac in specs:
                out.append((page, bid, self._extra_default(key, bid)))
        return out

    def _clear_extra_blocks(self):
        for blk in getattr(self, '_extra_blocks', []):
            try:
                self.block_layer.remove_widget(blk)
            except Exception:
                pass
        self._extra_blocks = []

    def _show_section(self, key):
        if self.auto_save_enabled:
            self._save_draft()
        self.current_section = key
        self._clear_extra_blocks()
        self.content.clear_widgets()
        panel = self._build_panel(key)
        self.content.add_widget(panel)
        block = getattr(self, 'section_block', None)
        page0 = 'workshop.' + key
        try:
            LAYOUT.pop(page0, None)
            LAYOUT.pop('workshop', None)
        except Exception:
            pass
        if block is not None:
            block.set_page(page0)
            block.refresh_bases()
        page = 'workshop.' + key
        for bid, widget in getattr(panel, 'layout_blocks', []):
            default = self._extra_default(key, bid)
            if default is None:
                continue
            extra = LayoutBlock(page, bid, default)
            extra.set_content(widget)
            self.block_layer.add_widget(extra)
            register(page, bid, extra)
            self._extra_blocks.append(extra)
            try:
                app = App.get_running_app()
                if app is not None and hasattr(app, 'menu_blocks_opacity'):
                    extra.opacity = float(app.menu_blocks_opacity)
            except Exception:
                pass

    def _build_panel(self, key):
        if key == 'home':
            return HomePanel(case=self.case)
        if key == 'cast':
            return CastEditorPanel(case=self.case)
        if key == 'relationships':
            return RelationshipsPanel(case=self.case)
        if key == 'location':
            return LocationEditorPanel(case=self.case)
        if key == 'evidence':
            return EvidenceEditorPanel(case=self.case)
        if key == 'coercion':
            return CoercionEditorPanel(case=self.case)
        if key == 'dialogue':
            return DialogueEditorPanel(case=self.case)
        if key == 'events':
            return EventsEditorPanel(case=self.case)
        if key == 'meta':
            return MetaEditorPanel(case=self.case)
        if key == 'verify':
            return VerifyPanel(case=self.case)
        if key == 'import':
            return ImportPanel(case=self.case)
        if key == 'notepad':
            return NotepadPanel(case=self.case)
        label = Label(text=f'SECTION: {key.upper()}\n\nSKELETON', font_name=self._font,
                      font_size='20sp', color=(1, 0, 0, 1), halign='center', valign='middle')
        label.bind(size=lambda inst, size: setattr(inst, 'text_size', (size[0], None)))
        return label

    def _go_menu(self, instance):
        self.manager.current = 'menu'


class HomePanel(BoxLayout):
    def __init__(self, case, **kwargs):
        super().__init__(orientation='vertical', spacing=10, padding=[10, 0, 0, 0], **kwargs)
        self.case = case
        info = (
            f"TITLE: {case.title}\n\n"
            f"CAST: {len(case.suspects)}/{case.cast_limit}\n"
            f"EVIDENCE/CLUES: {len(case.items)}\n"
            f"DIALOGUE NODES: {len(case.dialogue_nodes)}\n"
            f"EVENTS: {len(case.special_events)}/{case.event_limit}"
        )
        label = Label(text=info, font_name=_font(), font_size='18sp', color=(0.95, 0.93, 0.86, 1),
                      halign='left', valign='top')
        label.bind(size=lambda inst, size: setattr(inst, 'text_size', (size[0], None)))
        self.info_label = label

        self.verify_label = Label(text='', font_name=_font(), font_size='14sp', color=(1, 0.8, 0, 1),
                                  size_hint_y=None, height=34, halign='left', valign='middle')
        self.verify_label.bind(size=lambda inst, size: setattr(inst, 'text_size', (size[0], size[1])))
        self._update_verify()

        self.status_label = Label(text='', font_name=_font(), font_size='13sp', color=(0.7, 0.7, 0.7, 1),
                                  size_hint_y=None, height=34, halign='left', valign='middle')
        self.status_label.bind(size=lambda inst, size: setattr(inst, 'text_size', (size[0], size[1])))

        save_btn = Button(text='SAVE DRAFT', font_name=_font(), font_size='16sp',
                          background_color=(0.2, 0, 0, 1), color=(1, 1, 1, 1),
                          size_hint_y=None, height=60)
        save_btn.bind(on_press=self._save_draft)

        actions = BoxLayout(orientation='vertical', spacing=8)
        actions.add_widget(self.verify_label)
        actions.add_widget(self.status_label)
        actions.add_widget(save_btn)

        self.layout_blocks = [('info', label), ('verify_save', actions)]

    def _update_verify(self):
        gates = verify_gates(self.case)
        passed = sum(1 for g in gates if g['ok'])
        self.verify_label.text = f'VERIFY: {passed}/{len(gates)} GATES OK'

    def _save_draft(self, instance):
        app = App.get_running_app()
        draft_dir = Path(app.user_data_dir) / 'drafts'
        draft_dir.mkdir(parents=True, exist_ok=True)
        path = draft_dir / 'workshop_draft.json'
        try:
            path.write_text(json.dumps(self.case.to_dict(), indent=2))
            self.status_label.text = f'Saved {path}'
        except Exception as e:
            self.status_label.text = f'Save failed: {e}'


class CastEditorPanel(BoxLayout):
    ROLE_OPTIONS = ['(Unassigned)', 'Stranger', 'Relative', 'Friend', 'Enemy', 'Customer', 'Contractor']
    RELATION_OPTIONS = ['Spouse', 'Parent', 'Child', 'Sibling', 'Cousin', 'Aunt/Uncle',
                        'Niece/Nephew', 'Grandparent', 'In-Law', 'Other']
    TRIGGERS = ['ROOM_ENTRY', 'EVIDENCE_FOUND', 'MINUTE', 'ACCUSATION', 'MANUAL']

    def __init__(self, case, **kwargs):
        super().__init__(orientation='horizontal', spacing=8, **kwargs)
        self.case = case
        self.selected_key = case.killer_key or (next(iter(case.suspects)) if case.suspects else None)
        self._preset_key = None
        self._loading = False
        self._preset_characteristics = []
        self._preset_curses = []

        left = BoxLayout(orientation='vertical', size_hint_x=0.34, spacing=6)
        header = BoxLayout(orientation='horizontal', size_hint_y=None, height=52)
        header.add_widget(Label(text='CAST', font_name=_font(), font_size='18sp', color=(1, 0, 0, 1)))
        add_btn = Button(text='[+]', font_name=_font(), font_size='16sp', size_hint_x=None, width=64,
                         background_color=(0.2, 0, 0, 1), color=(1, 1, 1, 1))
        add_btn.bind(on_press=self._add_cast)
        header.add_widget(add_btn)
        left.add_widget(header)

        self.list_box = BoxLayout(orientation='vertical', spacing=2, size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter('height'))
        scroll = _scroll_view(size_hint=(1, 1))
        scroll.add_widget(self.list_box)
        left.add_widget(scroll)

        right = BoxLayout(orientation='vertical', spacing=6, padding=[10, 0, 0, 160], size_hint_y=None)
        right.bind(minimum_height=right.setter('height'))
        right_scroll = _scroll_view(size_hint=(1, 1))
        right_scroll.add_widget(right)

        self.mode_spinner = Spinner(text='Custom', values=['Custom', 'Established'], font_name=_font(), font_size='16sp', size_hint_y=None, height=56)
        self.mode_spinner.bind(text=self._on_mode)
        pool_names = [v.get('name', '') for _, v in _pool_entries()]
        self.est_spinner = Spinner(text=pool_names[0] if pool_names else '', values=pool_names, font_name=_font(), font_size='16sp', size_hint_y=None, height=56)
        self.est_spinner.bind(text=self._on_established)
        self.name_input = _StableInput(font_name=_font(), font_size='16sp', multiline=False, size_hint_y=None, height=56)
        room_opts = ['(Unassigned)'] + [room_display(r) for r in rooms_for(case.location_set)]
        self.room_spinner = Spinner(text='(Unassigned)', values=room_opts, font_name=_font(), font_size='16sp', size_hint_y=None, height=56)
        self.role_spinner = Spinner(text='Stranger', values=self.ROLE_OPTIONS, font_name=_font(), font_size='16sp', size_hint_y=None, height=56)
        self.role_spinner.bind(text=self._on_role)
        self.relation_spinner = Spinner(text=self.RELATION_OPTIONS[0], values=self.RELATION_OPTIONS, font_name=_font(), font_size='16sp', size_hint_y=None, height=56)
        self.age_input = _StableInput(font_name=_font(), font_size='16sp', multiline=False, size_hint_y=None, height=56)
        self.traits_input = _StableInput(font_name=_font(), font_size='16sp', multiline=False, size_hint_y=None, height=56)
        self.obs_traits_input = _StableInput(font_name=_font(), font_size='16sp', multiline=False, size_hint_y=None, height=56)
        self.bonds_input = _StableInput(font_name=_font(), font_size='16sp', multiline=True, size_hint_y=None, height=110)
        self.motive_input = _StableInput(font_name=_font(), font_size='16sp', multiline=True, size_hint_y=None, height=80)
        self.alibi_input = _StableInput(font_name=_font(), font_size='16sp', multiline=True, size_hint_y=None, height=88)
        self.description_input = _StableInput(font_name=_font(), font_size='16sp', multiline=True, size_hint_y=None, height=130)
        self.walkon_toggle = ToggleButton(text='WALK-ON: NO', font_name=_font(), font_size='16sp', background_color=(0.1, 0.1, 0.1, 1), color=(0.95, 0.93, 0.86, 1), size_hint_y=None, height=52)
        self.walkon_toggle.bind(state=self._on_walkon_state)
        self.walkon_trigger_spinner = Spinner(text='EVIDENCE_FOUND', values=self.TRIGGERS, font_name=_font(), font_size='16sp', size_hint_y=None, height=56)

        self.role_wrap = BoxLayout(orientation='vertical', spacing=4, size_hint_y=None)
        self.role_wrap.bind(minimum_height=self.role_wrap.setter('height'))
        self.role_wrap.add_widget(_cap('ROLE', size='14sp', color=(1, 0, 0, 1)))
        self.role_wrap.add_widget(self.role_spinner)
        self.relation_box = BoxLayout(orientation='vertical', spacing=4, size_hint_y=None)
        self.relation_box.bind(minimum_height=self.relation_box.setter('height'))
        self.relation_box.add_widget(_cap('RELATION', size='14sp', color=(1, 0, 0, 1)))
        self.relation_box.add_widget(self.relation_spinner)
        self.role_wrap.add_widget(self.relation_box)

        right.add_widget(_cap('TYPE', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.mode_spinner)
        right.add_widget(_cap('ESTABLISHED CAST', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.est_spinner)
        right.add_widget(_cap('NAME', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.name_input)
        right.add_widget(_cap('ROOM', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.room_spinner)
        right.add_widget(self.role_wrap)
        right.add_widget(_cap('AGE', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.age_input)
        right.add_widget(_cap('BONDS (TARGET: LABEL, ONE PER LINE)', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.bonds_input)
        right.add_widget(_cap('TRAITS (KILLER POOL, COMMA SEPARATED)', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.traits_input)
        right.add_widget(_cap('OBSERVABLE TRAITS (COMMA SEPARATED)', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.obs_traits_input)
        right.add_widget(_cap('MOTIVE', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.motive_input)
        right.add_widget(_cap('ALIBI', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.alibi_input)
        right.add_widget(_cap('EXAMINE DESCRIPTION', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.description_input)
        right.add_widget(self.walkon_toggle)
        right.add_widget(_cap('WALK-ON TRIGGER', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.walkon_trigger_spinner)

        save_btn = Button(text='SAVE CAST MEMBER', font_name=_font(), font_size='16sp', background_color=(0.2, 0, 0, 1), color=(1, 1, 1, 1), size_hint_y=None, height=56)
        save_btn.bind(on_press=self._save)
        right.add_widget(save_btn)
        delete_btn = Button(text='DELETE CAST', font_name=_font(), font_size='16sp', background_color=(0.2, 0, 0, 1), color=(1, 0, 0, 1), size_hint_y=None, height=56)
        delete_btn.bind(on_press=self._delete_cast)
        right.add_widget(delete_btn)
        self.status = Label(text='', font_name=_font(), font_size='13sp', color=(0.8, 0.8, 0.8, 1),
                            size_hint_y=None, height=34, halign='left', valign='middle')
        self.status.bind(size=lambda inst, size: setattr(inst, 'text_size', (size[0], size[1])))
        right.add_widget(self.status)

        self.add_widget(left)
        self.add_widget(right_scroll)
        self._refresh_list()
        self._load_selected()
        self._on_mode(self.mode_spinner, self.mode_spinner.text)
        self._on_walkon_state(self.walkon_toggle, self.walkon_toggle.state)

    def _on_walkon_state(self, toggle, state):
        self.walkon_trigger_spinner.disabled = (state != 'down')

    def _sync_relation(self, *a):
        show = self.role_spinner.text == 'Relative'
        present = self.relation_box in self.role_wrap.children
        if show and not present:
            self.role_wrap.add_widget(self.relation_box)
        elif not show and present:
            self.role_wrap.remove_widget(self.relation_box)

    def _on_role(self, spinner, text):
        self._sync_relation()

    def _on_mode(self, spinner, text):
        established = (text == 'Established')
        self.est_spinner.disabled = not established
        self.name_input.disabled = established
        self.age_input.disabled = established
        if established and not self._loading:
            self._on_established(self.est_spinner, self.est_spinner.text)
        if not established and not self._loading:
            self._preset_key = None

    def _on_established(self, spinner, text):
        if self._loading or self.mode_spinner.text != 'Established':
            return
        for k, v in _pool_entries():
            if v.get('name') == text:
                self._preset_key = k
                self.name_input.text = v.get('name', '')
                self.name_input.disabled = True
                self.age_input.text = str(v.get('age', 0))
                self.age_input.disabled = True
                role = v.get('role') or '(Unassigned)'
                if role not in self.ROLE_OPTIONS:
                    role = '(Unassigned)'
                self.role_spinner.text = role
                self.bonds_input.text = self._bonds_text(v.get('bonds', []))
                rel = v.get('relation') or self.RELATION_OPTIONS[0]
                if rel not in self.RELATION_OPTIONS:
                    rel = self.RELATION_OPTIONS[0]
                self.relation_spinner.text = rel
                self._preset_characteristics = list(v.get('characteristics', []))
                self._preset_curses = list(v.get('curses', []))
                self._sync_relation()
                return

    def _refresh_list(self):
        self.list_box.clear_widgets()
        for key, sus in self.case.suspects.items():
            label = ((sus.name or key).split() or [key])[0]
            if key == self.case.killer_key:
                label += " [KILLER]"
            if getattr(sus, "walk_on", False):
                label += " [WALK-ON]"
            btn = Button(text=label, font_name=_font(), font_size='15sp', background_color=(0.1, 0.1, 0.1, 1), color=(0.95, 0.93, 0.86, 1), size_hint_y=None, height=48)
            btn.bind(on_press=lambda inst, k=key: self._select(k))
            self.list_box.add_widget(btn)

    def _select(self, key):
        self.selected_key = key
        self._load_selected()
        self._refresh_list()

    def _load_selected(self):
        sus = self.case.suspects.get(self.selected_key)
        if not sus:
            return
        self._loading = True
        preset = getattr(sus, 'preset', '') or ''
        pool_entry = POOL.get(preset) if preset else None
        if pool_entry:
            self.mode_spinner.text = 'Established'
            self.est_spinner.text = pool_entry.get('name', '')
            self._preset_key = preset
            self._preset_characteristics = list(pool_entry.get('characteristics', []))
            self._preset_curses = list(pool_entry.get('curses', []))
        else:
            self.mode_spinner.text = 'Custom'
            self._preset_key = None
            self._preset_characteristics = []
            self._preset_curses = []
        self.name_input.text = sus.name or ""
        role = getattr(sus, "role", "") or '(Unassigned)'
        if role not in self.ROLE_OPTIONS:
            role = '(Unassigned)'
        self.role_spinner.text = role
        self.bonds_input.text = self._bonds_text(getattr(sus, "bonds", []) or [])
        rel = getattr(sus, "relation", "") or self.RELATION_OPTIONS[0]
        if rel not in self.RELATION_OPTIONS:
            rel = self.RELATION_OPTIONS[0]
        self.relation_spinner.text = rel
        self._sync_relation()
        age = getattr(sus, "age", 0) or 0
        self.age_input.text = str(age)
        ra = getattr(sus, 'room_assignment', '') or '(Unassigned)'
        if ra != '(Unassigned)':
            ra = room_display(ra)
        if ra not in self.room_spinner.values:
            ra = '(Unassigned)'
        self.room_spinner.text = ra
        self.traits_input.text = ", ".join(getattr(sus, "characteristics", []))
        self.obs_traits_input.text = ", ".join(getattr(sus, "traits", []))
        self.motive_input.text = getattr(sus, "motive", "") or ""
        self.alibi_input.text = getattr(sus, "alibi", "") or ""
        self.description_input.text = getattr(sus, "description", "") or ""
        self.walkon_toggle.state = 'down' if getattr(sus, "walk_on", False) else 'normal'
        self.walkon_toggle.text = 'WALK-ON: YES' if getattr(sus, "walk_on", False) else 'WALK-ON: NO'
        trig = getattr(sus, "walk_on_trigger", "") or 'EVIDENCE_FOUND'
        if trig not in self.TRIGGERS:
            trig = 'EVIDENCE_FOUND'
        self.walkon_trigger_spinner.text = trig
        self._on_mode(self.mode_spinner, self.mode_spinner.text)
        self._on_walkon_state(self.walkon_toggle, self.walkon_toggle.state)
        self._loading = False

    @staticmethod
    def _bonds_text(bonds):
        return '\n'.join(f"{b.get('target', '')}: {b.get('label', '')}" for b in (bonds or []))

    @staticmethod
    def _parse_bonds(text):
        out = []
        for line in (text or '').splitlines():
            if ':' not in line:
                continue
            target, label = line.split(':', 1)
            target = target.strip()
            label = label.strip()
            if target and label:
                out.append({'target': target, 'label': label})
        return out

    def _sync_walkon_event(self, key, sus):
        eid = f"WALKON-{key}"
        self.case.special_events = [e for e in self.case.special_events if e.event_id != eid]
        if getattr(sus, 'walk_on', False):
            trigger = getattr(sus, 'walk_on_trigger', '') or 'EVIDENCE_FOUND'
            self.case.special_events.append(SpecialEvent(
                event_id=eid, event_type='UNEXPECTED_VISITOR',
                trigger_mode='scripted', trigger=trigger,
                prose=f"{sus.name} walks in."))

    def _save(self, instance):
        sus = self.case.suspects.get(self.selected_key)
        if not sus:
            if len(self.case.suspects) >= self.case.cast_limit:
                self.status.text = 'Cast limit reached.'
                return
            idx = len(self.case.suspects) + 1
            key = f"cast_{idx}"
            while key in self.case.suspects:
                idx += 1
                key = f"cast_{idx}"
            sus = Suspect(name=self.name_input.text.strip() or f'Cast {idx}', role='Stranger')
            self.case.suspects[key] = sus
            self.selected_key = key
        try:
            established = self.mode_spinner.text == 'Established'
            pool_entry = None
            if established:
                if self._preset_key and self._preset_key in POOL:
                    pool_entry = POOL[self._preset_key]
                else:
                    for pk, pv in _pool_entries():
                        if pv.get('name') == self.est_spinner.text:
                            pool_entry = pv
                            self._preset_key = pk
                            break
            if pool_entry:
                sus.preset = self._preset_key or ''
                sus.name = pool_entry.get('name', sus.name)
                sus.age = int(pool_entry.get('age', sus.age or 0))
            else:
                sus.preset = ''
                sus.name = self.name_input.text.strip() or sus.name
                try:
                    sus.age = int(self.age_input.text.strip())
                except Exception:
                    pass
            role = self.role_spinner.text or '(Unassigned)'
            sus.role = '' if role == '(Unassigned)' else role
            sus.relation = self.relation_spinner.text if sus.role == 'Relative' else ''
            sus.bonds = self._parse_bonds(self.bonds_input.text)
            traits = [t.strip() for t in self.traits_input.text.split(',') if t.strip()]
            if pool_entry and not traits:
                traits = list(self._preset_characteristics or pool_entry.get('characteristics', []))
            sus.characteristics = traits
            sus.traits = [t.strip() for t in self.obs_traits_input.text.split(',') if t.strip()]
            if pool_entry:
                sus.curses = list(self._preset_curses or pool_entry.get('curses', []))
            else:
                sus.curses = draw_curses(sus.characteristics)
            sus.motive = self.motive_input.text.strip()
            sus.alibi = self.alibi_input.text.strip()
            sus.description = self.description_input.text.strip()
            sus.walk_on = self.walkon_toggle.state == 'down'
            sus.walk_on_trigger = self.walkon_trigger_spinner.text if sus.walk_on else ''
            room = self.room_spinner.text
            if room != '(Unassigned)':
                for r in rooms_for(self.case.location_set):
                    if room_display(r) == room:
                        room = r
                        break
            sus.room_assignment = '' if room == '(Unassigned)' else room
            sync_cast_room(self.case, self.selected_key, sus.room_assignment)
            self._sync_walkon_event(self.selected_key, sus)
            self._refresh_list()
            self.status.text = f'Saved Cast: {sus.name}'
        except Exception as e:
            self.status.text = f'Save failed: {e}'

    def _add_cast(self, instance):
        if len(self.case.suspects) >= self.case.cast_limit:
            return
        idx = len(self.case.suspects) + 1
        key = f"cast_{idx}"
        while key in self.case.suspects:
            idx += 1
            key = f"cast_{idx}"
        self.case.suspects[key] = Suspect(name=f"Cast {idx}", role='Stranger', walk_on_trigger='EVIDENCE_FOUND')
        self.selected_key = key
        self._refresh_list()
        self._load_selected()

    def _delete_cast(self, instance):
        if not self.selected_key or self.selected_key not in self.case.suspects:
            return
        if self.selected_key == self.case.killer_key:
            return
        self.case.special_events = [e for e in self.case.special_events if e.event_id != f"WALKON-{self.selected_key}"]
        del self.case.suspects[self.selected_key]
        self.selected_key = self.case.killer_key or (next(iter(self.case.suspects)) if self.case.suspects else None)
        self._refresh_list()
        self._load_selected()

class RelationshipsPanel(BoxLayout):
    ROLE_ORDER = ['Relative', 'Friend', 'Enemy', 'Customer', 'Contractor', 'Stranger', 'Unassigned']
    RELATION_ORDER = ['Spouse', 'Parent', 'Child', 'Sibling', 'Cousin', 'Aunt/Uncle',
                      'Niece/Nephew', 'Grandparent', 'In-Law', 'Other']

    def __init__(self, case, **kwargs):
        super().__init__(orientation='vertical', spacing=10, padding=[12, 8, 0, 0], **kwargs)
        self.case = case
        victim = (case.victim.name if case.victim and case.victim.name else 'VICTIM')
        lines = ['RELATIONSHIP TREE', f'VICTIM: {victim}', '']

        def target_name(target):
            t = (target or '').strip()
            low = t.lower()
            if low in ('victim', 'victim_name') or low == victim.lower():
                return victim
            if t in case.suspects:
                return case.suspects[t].name
            if t in POOL:
                return POOL[t].get('name', t)
            return t

        def bond_lines(sus):
            out = []
            for b in (getattr(sus, 'bonds', []) or []):
                tn = target_name(b.get('target', ''))
                lab = (b.get('label', '') or '').strip()
                if not tn and not lab:
                    continue
                out.append(f'{tn}: {lab}' if lab else tn)
            return out

        groups = {r: [] for r in self.ROLE_ORDER}
        for key, sus in case.suspects.items():
            role = getattr(sus, 'role', '') or 'Unassigned'
            if role not in groups:
                role = 'Unassigned'
            canon = ''
            preset = getattr(sus, 'preset', '')
            if preset and preset in POOL:
                pv = POOL[preset]
                prole = pv.get('role', '') or 'Unassigned'
                prel = pv.get('relation', '')
                if role == prole and (role != 'Relative' or (getattr(sus, 'relation', '') or '') == prel):
                    canon = ' [canonical]'
                else:
                    canon = ' [non-canonical]'
            groups[role].append((key, sus, canon))
        for role in self.ROLE_ORDER:
            members = groups.get(role) or []
            if not members:
                continue
            lines.append(f'├─ {role.upper()}')
            if role == 'Relative':
                by_rel = {}
                for key, sus, canon in members:
                    rel = getattr(sus, 'relation', '') or 'Other'
                    by_rel.setdefault(rel, []).append((key, sus, canon))
                for rel in self.RELATION_ORDER + sorted(set(by_rel) - set(self.RELATION_ORDER)):
                    if rel not in by_rel:
                        continue
                    lines.append(f'│  ├─ {rel}')
                    for key, sus, canon in by_rel[rel]:
                        extra = ''
                        if getattr(sus, 'walk_on', False):
                            extra += f" (walk-on: {getattr(sus, 'walk_on_trigger', '') or 'EVIDENCE_FOUND'})"
                        lines.append(f'│  │  • {sus.name} [{key}]{canon}{extra}')
                        for bl in bond_lines(sus):
                            lines.append(f'│  │    - {bl}')
            else:
                for key, sus, canon in members:
                    extra = ''
                    if getattr(sus, 'walk_on', False):
                        extra += f" (walk-on: {getattr(sus, 'walk_on_trigger', '') or 'EVIDENCE_FOUND'})"
                    lines.append(f'│  • {sus.name} [{key}]{canon}{extra}')
                    for bl in bond_lines(sus):
                        lines.append(f'│    - {bl}')
        lines.append('')
        lines.append('Tree updates whenever a cast member or relationship changes.')
        scroll = _scroll_view(size_hint=(1, 1), do_scroll_x=False)
        content = BoxLayout(orientation='vertical', size_hint_y=None, padding=[6, 6, 6, 6])
        content.bind(minimum_height=content.setter('height'))
        lbl = Label(text='\n'.join(lines), font_name=_font(), font_size='16sp',
                    color=(0.95, 0.93, 0.86, 1), halign='left', valign='top',
                    size_hint_y=None)
        lbl.bind(width=lambda inst, w: setattr(inst, 'text_size', (w, None)))
        lbl.bind(texture_size=lambda inst, s: setattr(inst, 'height', s[1] + 24))
        content.add_widget(lbl)
        scroll.add_widget(content)
        self.add_widget(scroll)


class LocationEditorPanel(BoxLayout):
    def __init__(self, case, **kwargs):
        super().__init__(orientation='vertical', spacing=10, padding=[12, 8, 0, 0], **kwargs)
        self.case = case
        self._current_room = None
        self._loading = False
        self._display_to_slug = {}

        self.add_widget(Label(text='LOCATION SET', font_name=_font(), font_size='16sp', color=(1, 0, 0, 1), size_hint_y=None, height=36, halign='left'))
        names = [k.replace('_', ' ').title() for k in LOCATION_SETS.keys()]
        current = self.case.location_set.replace('_', ' ').title() if self.case.location_set in LOCATION_SETS else 'Select a location'
        self.spinner = Spinner(text=current, values=names, font_name=_font(), font_size='18sp', size_hint_y=None, height=60)
        self.spinner.bind(text=self._on_set)
        self.add_widget(self.spinner)

        self.add_widget(_cap('ROOM', size='14sp', color=(1, 0, 0, 1)))
        self.room_spinner = Spinner(text='', values=[], font_name=_font(), font_size='16sp', size_hint_y=None, height=52)
        self.room_spinner.bind(text=self._on_room)
        self.add_widget(self.room_spinner)

        self.assigned_label = Label(text='ASSIGNED CAST: (none)', font_name=_font(), font_size='14sp',
                                    color=(0.9, 0.88, 0.82, 1), halign='left', valign='top',
                                    size_hint_y=None, height=72)
        self.assigned_label.bind(size=lambda inst, size: setattr(inst, 'text_size', (size[0], size[1])))
        self.add_widget(self.assigned_label)

        self.add_widget(_cap('ROOM PROSE', size='14sp', color=(1, 0, 0, 1)))
        self.prose_input = _StableInput(font_name=_font(), font_size='15sp', multiline=True, size_hint_y=None, height=260)
        self.add_widget(self.prose_input)

        save_btn = Button(text='SAVE ROOM', font_name=_font(), font_size='16sp', background_color=(0.2, 0, 0, 1), color=(1, 1, 1, 1), size_hint_y=None, height=56)
        save_btn.bind(on_press=self._save_room)
        self.add_widget(save_btn)

        self.status = Label(text='', font_name=_font(), font_size='13sp', color=(0.8, 0.8, 0.8, 1),
                            size_hint_y=None, height=36, halign='left', valign='middle')
        self.status.bind(size=lambda i, s: setattr(i, 'text_size', (s[0], s[1])))
        self.add_widget(self.status)

        self.add_widget(_cap('SAVED ROOMS', size='14sp', color=(1, 0, 0, 1)))
        self.saved_box = BoxLayout(orientation='vertical', spacing=4, size_hint_y=None)
        self.saved_box.bind(minimum_height=self.saved_box.setter('height'))
        saved_scroll = _scroll_view(size_hint=(1, 1), do_scroll_x=False)
        saved_scroll.add_widget(self.saved_box)
        self.add_widget(saved_scroll)

        self._refresh_rooms()

    def _ensure_locations(self):
        rooms = list(rooms_for(self.case.location_set))
        if not rooms:
            rooms = list(self.case.locations.keys())
        for room in rooms:
            if room not in self.case.locations:
                self.case.locations[room] = Location(desc='')
        return rooms

    def _refresh_rooms(self):
        rooms = self._ensure_locations()
        keep = self._current_room
        self._loading = True
        self._display_to_slug = {room_display(r): r for r in rooms}
        self.room_spinner.values = list(self._display_to_slug.keys()) if rooms else ['']
        if keep in rooms:
            self.room_spinner.text = room_display(keep)
        elif rooms:
            self.room_spinner.text = room_display(rooms[0])
        else:
            self.room_spinner.text = ''
        self._loading = False
        self._on_room(self.room_spinner, self.room_spinner.text)

    def _save_current_desc(self):
        if not self._current_room:
            return
        loc = self.case.locations.get(self._current_room)
        if loc is not None:
            loc.desc = self.prose_input.text

    def _on_set(self, spinner, text):
        for k in LOCATION_SETS.keys():
            if k.replace('_', ' ').title() == text:
                self._save_current_desc()
                self.case.location_set = k
                self._current_room = None
                self._refresh_rooms()
                break

    def _on_room(self, spinner, text):
        if self._loading:
            return
        room = self._display_to_slug.get(text, text)
        if self._current_room and self._current_room != room:
            self._save_current_desc()
        self._current_room = room or None
        loc = self.case.locations.get(self._current_room)
        self.prose_input.text = loc.desc if loc else ''
        self._refresh_assigned()
        self._refresh_saved()

    def _refresh_assigned(self):
        room = self._current_room
        names = [sus.name for key, sus in self.case.suspects.items()
                 if getattr(sus, 'room_assignment', '') == room]
        if not names and room in self.case.locations:
            names = [self.case.suspects[k].name for k in self.case.locations[room].suspects
                     if k in self.case.suspects]
        self.assigned_label.text = 'ASSIGNED CAST: ' + (', '.join(names) if names else '(none)')

    def _refresh_saved(self):
        self.saved_box.clear_widgets()
        for room, loc in self.case.locations.items():
            if not (loc.desc or '').strip():
                continue
            row = BoxLayout(orientation='horizontal', spacing=8, size_hint_y=None, height=46)
            lbl = Label(text=f'Room Saved: {room_display(room)}', font_name=_font(), font_size='14sp',
                        color=(0.9, 0.88, 0.82, 1), halign='left', valign='middle')
            lbl.bind(size=lambda inst, size: setattr(inst, 'text_size', (size[0], size[1])))
            edit_btn = Button(text='[edit]', font_name=_font(), font_size='14sp', size_hint_x=None, width=90,
                              background_color=(0.2, 0, 0, 1), color=(1, 1, 1, 1))
            edit_btn.bind(on_press=lambda inst, r=room: self._edit_room(r))
            row.add_widget(lbl)
            row.add_widget(edit_btn)
            self.saved_box.add_widget(row)

    def _edit_room(self, room):
        if room not in self.case.locations:
            return
        self._save_current_desc()
        self._current_room = room
        self.prose_input.text = self.case.locations[room].desc or ''
        self._loading = True
        self.room_spinner.text = room_display(room)
        self._loading = False
        self._refresh_assigned()
        self._refresh_saved()

    def _save_room(self, instance):
        self._save_current_desc()
        self.status.text = f"Room Saved: {room_display(self._current_room)}" if self._current_room else ''
        self._refresh_assigned()
        self._refresh_saved()


class MultiSelectField(BoxLayout):
    def __init__(self, title, options, on_change=None, **kwargs):
        super().__init__(orientation='vertical', spacing=4, size_hint_y=None, height=120, **kwargs)
        self.options = list(options)
        self.values = []
        self.excluded = set()
        self.on_change = on_change
        self.add_widget(_cap(title, size='14sp', color=(1, 0, 0, 1)))
        row = BoxLayout(orientation='horizontal', spacing=4, size_hint_y=None, height=48)
        self.spinner = Spinner(text=self.options[0] if self.options else '', values=self.options, font_name=_font(), font_size='16sp', size_hint_y=None, height=48)
        row.add_widget(self.spinner)
        add_btn = Button(text='[+]', font_name=_font(), font_size='16sp', size_hint_x=None, width=60, background_color=(0.2, 0, 0, 1), color=(1, 1, 1, 1))
        add_btn.bind(on_press=self._add)
        row.add_widget(add_btn)
        self.add_widget(row)
        bottom = BoxLayout(orientation='horizontal', spacing=4, size_hint_y=None, height=40)
        self.label = Label(text='(none)', font_name=_font(), font_size='13sp', color=(0.8, 0.8, 0.8, 1), halign='left', valign='middle')
        self.label.bind(size=lambda inst, size: setattr(inst, 'text_size', (size[0], None)))
        bottom.add_widget(self.label)
        clear_btn = Button(text='CLEAR', font_name=_font(), font_size='14sp', size_hint_x=None, width=90, background_color=(0.2, 0, 0, 1), color=(1, 0, 0, 1))
        clear_btn.bind(on_press=self._clear)
        bottom.add_widget(clear_btn)
        self.add_widget(bottom)

    def set_values(self, vals):
        self.values = []
        for v in vals:
            if v and v not in self.values:
                self.values.append(v)
        self._refresh()

    def set_excluded(self, values):
        self.excluded = set(values)
        if any(v in self.excluded for v in self.values):
            self.values = [v for v in self.values if v not in self.excluded]
        self._refresh_options()
        self._refresh()

    def _refresh_options(self):
        opts = [o for o in self.options if o not in self.excluded]
        self.spinner.values = opts if opts else ['']
        if self.spinner.text not in self.spinner.values:
            self.spinner.text = self.spinner.values[0]

    def _refresh(self):
        self.label.text = ", ".join(self.values) if self.values else "(none)"

    def _changed(self):
        self._refresh()
        if self.on_change:
            self.on_change(self)

    def _add(self, instance):
        val = self.spinner.text
        if val and val in self.excluded:
            return
        if val and val not in self.values:
            self.values.append(val)
            self._changed()

    def _clear(self, instance):
        if self.values:
            self.values = []
            self._changed()


class EvidenceEditorPanel(BoxLayout):
    def __init__(self, case, **kwargs):
        super().__init__(orientation='horizontal', spacing=8, **kwargs)
        self.case = case
        self.selected_id = next(iter(case.items)) if case.items else None
        self._rooms = rooms_for(case.location_set)
        self._tags = list(dict.fromkeys((tags_for(case.location_set) or ['Custom']) + ['Alibi', 'Motive']))
        self._suspect_names = self._names()
        self._room_map = {}
        self._loading = False

        left = BoxLayout(orientation='vertical', size_hint_x=0.34, spacing=8)
        header = _make_header('EVIDENCE', self._new_draft)
        self.layout_blocks = [('header', header)]

        self.list_box = BoxLayout(orientation='vertical', spacing=4, size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter('height'))
        scroll = _scroll_view(size_hint=(1, 1))
        scroll.add_widget(self.list_box)
        left.add_widget(scroll)

        right = BoxLayout(orientation='vertical', spacing=10, padding=[14, 6, 0, 0], size_hint_y=None)
        right.bind(minimum_height=right.setter('height'))
        right_scroll = _scroll_view(size_hint=(1, 1))
        right_scroll.add_widget(right)

        self.id_label = _cap('-', size='14sp', color=(0.8, 0.8, 0.8, 1))
        self.display_input = _StableInput(font_name=_font(), font_size='16sp', multiline=False, size_hint_y=None, height=48)
        self.type_spinner = Spinner(text='evidence', values=['evidence', 'clue', 'alibi', 'motive'], font_name=_font(), font_size='16sp', size_hint_y=None, height=48)
        self.category_spinner = Spinner(text=self._tags[0], values=self._tags, font_name=_font(), font_size='16sp', size_hint_y=None, height=48)
        self.prose_input = _StableInput(font_name=_font(), font_size='16sp', multiline=True, size_hint_y=None, height=120)
        self.room_spinner = Spinner(text='', values=[], font_name=_font(), font_size='16sp', size_hint_y=None, height=48)
        self.spot_type_spinner = Spinner(text='object', values=['object', 'area'], font_name=_font(), font_size='16sp', size_hint_y=None, height=48)
        self.spot_spinner = Spinner(text='', values=[''], font_name=_font(), font_size='16sp', size_hint_y=None, height=48)
        self.acquisition_spinner = Spinner(text='examine', values=['search', 'examine', 'take', 'body_search', 'coercion', 'container_open', 'ask'], font_name=_font(), font_size='16sp', size_hint_y=None, height=48)
        self.implicates_field = MultiSelectField('IMPLICATES', options=self._suspect_names, on_change=self._cross_changed)
        self.exonerates_field = MultiSelectField('EXONERATES', options=self._suspect_names, on_change=self._cross_changed)
        self.misleading_toggle = ToggleButton(text='MISLEADING: FALSE', font_name=_font(), font_size='18sp', background_color=(0.1, 0.1, 0.1, 1), color=(0.95, 0.93, 0.86, 1), size_hint_y=None, height=64, padding=(16, 12))
        self.misleading_toggle.bind(state=self._on_misleading)

        self.room_spinner.bind(text=self._on_room)
        self.type_spinner.bind(text=self._on_type)
        self.spot_type_spinner.bind(text=self._on_spot_type)

        right.add_widget(_cap('ITEM ID', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.id_label)
        right.add_widget(Widget(size_hint_y=None, height=18))
        right.add_widget(_cap('DISPLAY NAME', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.display_input)
        right.add_widget(_cap('TYPE', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.type_spinner)
        right.add_widget(_cap('CATEGORY', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.category_spinner)
        right.add_widget(_cap('PROSE', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.prose_input)
        right.add_widget(_cap('ROOM / CAST', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.room_spinner)
        right.add_widget(_cap('SPOT TYPE', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.spot_type_spinner)
        right.add_widget(_cap('SPOT', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.spot_spinner)
        right.add_widget(_cap('ACQUISITION', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.acquisition_spinner)
        right.add_widget(self.implicates_field)
        right.add_widget(self.exonerates_field)
        right.add_widget(_cap('MISLEADING', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.misleading_toggle)

        save_btn = Button(text='SAVE EVIDENCE', font_name=_font(), font_size='18sp', background_color=(0.2, 0, 0, 1), color=(1, 1, 1, 1), size_hint_y=None, height=68, padding=(16, 12))
        save_btn.bind(on_press=self._save)
        right.add_widget(save_btn)

        delete_btn = Button(text='DELETE EVIDENCE', font_name=_font(), font_size='18sp', background_color=(0.2, 0, 0, 1), color=(1, 0, 0, 1), size_hint_y=None, height=68, padding=(16, 12))
        delete_btn.bind(on_press=self._delete_item)
        right.add_widget(delete_btn)

        self.add_widget(left)
        self.add_widget(right_scroll)
        self._refresh_rooms()
        self._refresh_list()
        if self.case.items:
            self._load_selected()
        else:
            self._new_draft()

    def _names(self):
        out = []
        for key, sus in self.case.suspects.items():
            n = (sus.name or key).strip()
            if n and n not in out:
                out.append(n)
        if 'Unknown' not in out:
            out.append('Unknown')
        return out

    def _sync_names(self):
        names = self._names()
        if names != self._suspect_names:
            self._suspect_names = names
            self.implicates_field.options = names
            self.exonerates_field.options = names
            self.implicates_field._refresh_options()
            self.exonerates_field._refresh_options()

    def _cross_changed(self, field):
        if field is self.implicates_field:
            self.exonerates_field.set_excluded(field.values)
        else:
            self.implicates_field.set_excluded(field.values)

    def _on_misleading(self, instance, state):
        instance.text = 'MISLEADING: TRUE' if state == 'down' else 'MISLEADING: FALSE'

    def _on_type(self, spinner, text):
        if text == 'alibi':
            self.category_spinner.text = 'Alibi'
        elif text == 'motive':
            self.category_spinner.text = 'Motive'
        if text == 'clue':
            self.implicates_field.set_values([])
            self.exonerates_field.set_values([])
            self._cross_changed(self.implicates_field)
        self._refresh_rooms()
        if text in ('alibi', 'motive'):
            self.acquisition_spinner.text = 'ask'

    def _refresh_rooms(self):
        old_value = self._room_value()
        self._sync_names()
        options = [room_display(r).upper() for r in self._rooms]
        mapping = {room_display(r).upper(): r for r in self._rooms}
        options.append('CAST')
        mapping['CAST'] = 'CAST'
        self._room_map = mapping
        self.room_spinner.values = options if options else ['']
        self._set_room_value(old_value)
        self._refresh_spot_types()

    def _room_value(self):
        if not hasattr(self, '_room_map'):
            return ''
        return self._room_map.get(self.room_spinner.text, self.room_spinner.text)

    def _set_room_value(self, value):
        for label, val in self._room_map.items():
            if val == value or label == value:
                self.room_spinner.text = label
                return
        if self.room_spinner.values:
            self.room_spinner.text = self.room_spinner.values[0]
        else:
            self.room_spinner.text = ''

    def _on_room(self, spinner, text):
        self._refresh_spot_types()
        self._refresh_spots()

    def _refresh_spot_types(self):
        if self._room_map.get(self.room_spinner.text, self.room_spinner.text) == 'CAST':
            vals = [n.upper() for n in self._names()] or ['']
        else:
            vals = ['object', 'area']
        self.spot_type_spinner.values = vals
        if self.spot_type_spinner.text not in vals:
            self.spot_type_spinner.text = vals[0]

    def _on_spot_type(self, spinner, text):
        self._refresh_spots()

    def _refresh_spots(self):
        room = self._room_map.get(self.room_spinner.text, self.room_spinner.text)
        if room == 'CAST':
            self.spot_spinner.values = ['']
            self.spot_spinner.text = ''
            return
        if room not in self._rooms:
            room = ''
        st = self.spot_type_spinner.text
        if st == 'object':
            opts = objects_for(room) if room else []
        elif st == 'area':
            opts = areas_for(room) if room else []
        else:
            opts = []
        if not opts:
            opts = ['']
        self.spot_spinner.values = opts
        if self.spot_spinner.text not in opts:
            self.spot_spinner.text = opts[0]

    def _refresh_list(self):
        self.list_box.clear_widgets()
        for item_id, item in self.case.items.items():
            label = f"Saved Evidence: {item.display_name or item_id}  [edit]"
            if item.item_type != 'evidence':
                label += " [" + item.item_type.upper() + "]"
            btn = Button(text=label, font_name=_font(), font_size='15sp', background_color=(0.1, 0.1, 0.1, 1), color=(0.95, 0.93, 0.86, 1), size_hint_y=None, height=52)
            btn.bind(on_press=lambda inst, iid=item_id: self._select(iid))
            self.list_box.add_widget(btn)

    def _select(self, item_id):
        self.selected_id = item_id
        self._load_selected()
        self._refresh_list()

    def _next_id(self):
        idx = len(self.case.items) + 1
        while f"E-{idx:02d}" in self.case.items:
            idx += 1
        return f"E-{idx:02d}"

    def _new_draft(self, instance=None):
        self.selected_id = None
        self._loading = True
        self.id_label.text = self._next_id() + ' (new)'
        self.display_input.text = ''
        self.type_spinner.text = 'evidence'
        if self._tags:
            self.category_spinner.text = self._tags[0]
        self.prose_input.text = ''
        self._refresh_rooms()
        self._set_room_value(self._rooms[0] if self._rooms else '')
        self._refresh_spots()
        if self.spot_spinner.values:
            self.spot_spinner.text = self.spot_spinner.values[0]
        self.acquisition_spinner.text = 'examine'
        self.implicates_field.set_values([])
        self.exonerates_field.set_values([])
        self._cross_changed(self.implicates_field)
        self.misleading_toggle.state = 'normal'
        self.misleading_toggle.text = 'MISLEADING: FALSE'
        self._loading = False
        self._refresh_list()

    def _load_selected(self):
        item = self.case.items.get(self.selected_id)
        if not item:
            return
        self._loading = True
        self.id_label.text = item.item_id
        self.display_input.text = item.display_name
        self.type_spinner.text = item.item_type
        if item.category not in self.category_spinner.values:
            self.category_spinner.values = list(self.category_spinner.values) + [item.category]
        self.category_spinner.text = item.category
        self.prose_input.text = item.prose
        self._refresh_rooms()
        self._set_room_value(item.room)
        self._refresh_spot_types()
        if item.room == 'CAST':
            vals = [n.upper() for n in self._names()]
            want = (item.spot or '').upper()
            self.spot_type_spinner.text = want if want in vals else (vals[0] if vals else '')
        elif item.spot_type in ('object', 'area'):
            self.spot_type_spinner.text = item.spot_type
        else:
            self.spot_type_spinner.text = 'object'
        self._refresh_spots()
        if item.spot in self.spot_spinner.values:
            self.spot_spinner.text = item.spot
        elif self.spot_spinner.values:
            self.spot_spinner.text = self.spot_spinner.values[0]
        else:
            self.spot_spinner.text = ''
        self.acquisition_spinner.text = item.acquisition
        self.implicates_field.set_values(item.implicates)
        self.exonerates_field.set_values(item.exonerates)
        self._cross_changed(self.implicates_field)
        self.misleading_toggle.state = 'down' if item.misleading else 'normal'
        self.misleading_toggle.text = 'MISLEADING: TRUE' if item.misleading else 'MISLEADING: FALSE'
        self._loading = False

    def _save(self, instance):
        item = self.case.items.get(self.selected_id)
        if item is None:
            iid = self._next_id()
            item = InvestigationItem(item_id=iid, display_name='')
            self.case.items[iid] = item
            self.selected_id = iid
        item.display_name = self.display_input.text.strip() or item.display_name or 'Evidence'
        new_type = self.type_spinner.text.strip().lower()
        if new_type in ("evidence", "clue", "alibi", "motive"):
            item.item_type = new_type
        item.category = self.category_spinner.text
        item.prose = self.prose_input.text.strip()
        room_val = self._room_value()
        item.room = room_val
        if room_val == 'CAST':
            item.spot_type = 'character'
            chosen = self.spot_type_spinner.text
            item.spot = next((n for n in self._names() if n.upper() == chosen), chosen)
        else:
            item.spot_type = self.spot_type_spinner.text
            item.spot = self.spot_spinner.text
        new_acq = self.acquisition_spinner.text.strip().lower()
        if new_acq in ("search", "examine", "take", "body_search", "coercion", "container_open", "ask"):
            item.acquisition = new_acq
        if item.item_type == 'clue':
            item.implicates = []
            item.exonerates = []
            self.implicates_field.set_values([])
            self.exonerates_field.set_values([])
        else:
            item.implicates = list(self.implicates_field.values)
            item.exonerates = list(self.exonerates_field.values)
        item.misleading = self.misleading_toggle.state == 'down'
        self._refresh_list()
        self._new_draft()

    def _delete_item(self, instance):
        if self.selected_id in self.case.items:
            del self.case.items[self.selected_id]
        self.selected_id = None
        self._refresh_list()
        self._new_draft()


class CoercionEditorPanel(BoxLayout):
    TRIGGERS = ['FIGHT', 'INTIMIDATE', 'BRIBE', 'PERSUADE', 'DECEIVE']

    def __init__(self, case, **kwargs):
        super().__init__(orientation='horizontal', spacing=8, **kwargs)
        self.case = case
        self.selected_idx = 0 if case.coercion_rules else None

        left = BoxLayout(orientation='vertical', size_hint_x=0.34, spacing=8)
        header = _make_header('COERCION', self._add_rule)
        self.layout_blocks = [('header', header)]

        self.list_box = BoxLayout(orientation='vertical', spacing=2, size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter('height'))
        scroll = _scroll_view(size_hint=(1, 1))
        scroll.add_widget(self.list_box)
        left.add_widget(scroll)

        right = BoxLayout(orientation='vertical', spacing=6, padding=[10, 0, 0, 0])
        hint = Label(text='SUSPECT = who. TRIGGER = how. EFFECT = what it reveals.', font_name=_font(), font_size='13sp', color=(1, 0.8, 0, 1), size_hint_y=None, height=56, halign='left', valign='middle')
        hint.bind(size=lambda inst, size: setattr(inst, 'text_size', (size[0], size[1])))
        right.add_widget(hint)
        self.suspect_spinner = Spinner(text='', values=[k for k in case.suspects], font_name=_font(), font_size='16sp', size_hint_y=None, height=48)
        self.trigger_spinner = Spinner(text='FIGHT', values=self.TRIGGERS, font_name=_font(), font_size='16sp', size_hint_y=None, height=48)
        self.effect_input = _StableInput(font_name=_font(), font_size='16sp', multiline=False, size_hint_y=None, height=48)

        right.add_widget(_cap('SUSPECT', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.suspect_spinner)
        right.add_widget(_cap('TRIGGER', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.trigger_spinner)
        right.add_widget(_cap('EFFECT', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.effect_input)

        save_btn = Button(text='SAVE RULE', font_name=_font(), font_size='16sp', background_color=(0.2, 0, 0, 1), color=(1, 1, 1, 1), size_hint_y=None, height=56)
        save_btn.bind(on_press=self._save)
        right.add_widget(save_btn)

        delete_btn = Button(text='DELETE RULE', font_name=_font(), font_size='16sp', background_color=(0.2, 0, 0, 1), color=(1, 0, 0, 1), size_hint_y=None, height=56)
        delete_btn.bind(on_press=self._delete_rule)
        right.add_widget(delete_btn)

        self.add_widget(left)
        self.add_widget(right)
        self._refresh_list()
        self._load_selected()

    def _refresh_list(self):
        self.list_box.clear_widgets()
        for i, rule in enumerate(self.case.coercion_rules):
            btn = Button(text=f"Who: {rule.suspect_key}\nHow: {rule.trigger}", font_name=_font(), font_size='15sp',
                         background_color=(0.1, 0.1, 0.1, 1), color=(0.95, 0.93, 0.86, 1), size_hint_y=None, height=84)
            btn.bind(size=lambda inst, size: setattr(inst, 'text_size', (size[0], None)))
            btn.bind(on_press=lambda inst, idx=i: self._select(idx))
            self.list_box.add_widget(btn)

    def _select(self, idx):
        self.selected_idx = idx
        self._load_selected()
        self._refresh_list()

    def _load_selected(self):
        if self.selected_idx is None or self.selected_idx >= len(self.case.coercion_rules):
            return
        rule = self.case.coercion_rules[self.selected_idx]
        if rule.suspect_key in self.suspect_spinner.values:
            self.suspect_spinner.text = rule.suspect_key
        if rule.trigger in self.trigger_spinner.values:
            self.trigger_spinner.text = rule.trigger
        self.effect_input.text = rule.effect

    def _save(self, instance):
        if self.selected_idx is None or self.selected_idx >= len(self.case.coercion_rules):
            return
        rule = self.case.coercion_rules[self.selected_idx]
        rule.suspect_key = self.suspect_spinner.text
        rule.trigger = self.trigger_spinner.text
        rule.effect = self.effect_input.text.strip()
        self._refresh_list()

    def _add_rule(self, instance):
        if not self.case.suspects:
            return
        first = next(iter(self.case.suspects))
        self.case.coercion_rules.append(CoercionRule(suspect_key=first, trigger='FIGHT', effect=''))
        self.selected_idx = len(self.case.coercion_rules) - 1
        self._refresh_list()
        self._load_selected()

    def _delete_rule(self, instance):
        if self.selected_idx is None or self.selected_idx >= len(self.case.coercion_rules):
            return
        self.case.coercion_rules.pop(self.selected_idx)
        self.selected_idx = 0 if self.case.coercion_rules else None
        self._refresh_list()
        self._load_selected()


class DialogueEditorPanel(BoxLayout):
    CATEGORIES = ['introduction', 'alibi', 'motive', 'gossip', 'confrontation', 'fight', 'surrender', 'cuff', 'reaction_evidence', 'reaction_event', 'reaction_suspect']
    BP_KINDS = [('introduction', 'Introduction'), ('seen_anything', 'Seen Anything'),
                ('about_victim', 'About Victim'), ('about_other', 'About Others')]

    def __init__(self, case, **kwargs):
        super().__init__(orientation='horizontal', spacing=8, **kwargs)
        self.case = case
        self.selected_kind = 'node'
        self.selected_id = case.dialogue_nodes[0].node_id if case.dialogue_nodes else None
        self.selected_gossip = None
        self.bp_speaker = None
        self.bp_kind = 'introduction'
        self._loading = False

        left = BoxLayout(orientation='vertical', size_hint_x=0.34, spacing=8)
        header = _make_header('DIALOGUE', self._add_node)
        self.layout_blocks = [('header', header)]

        self.list_box = BoxLayout(orientation='vertical', spacing=4, size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter('height'))
        scroll = _scroll_view(size_hint=(1, 1))
        scroll.add_widget(self.list_box)
        left.add_widget(scroll)

        right = BoxLayout(orientation='vertical', spacing=10, padding=[14, 6, 0, 0], size_hint_y=None)
        right.bind(minimum_height=right.setter('height'))
        self.right_box = right
        right_scroll = _scroll_view(size_hint=(1, 1))
        right_scroll.add_widget(right)

        self.node_box = BoxLayout(orientation='vertical', spacing=10, size_hint_y=None)
        self.node_box.bind(minimum_height=self.node_box.setter('height'))
        self.id_label = _cap('-', size='14sp', color=(0.8, 0.8, 0.8, 1))
        self.category_spinner = Spinner(text='introduction', values=self.CATEGORIES, font_name=_font(), font_size='16sp', size_hint_y=None, height=48)
        self.speaker_input = _StableInput(font_name=_font(), font_size='16sp', multiline=False, size_hint_y=None, height=48)
        self.target_input = _StableInput(font_name=_font(), font_size='16sp', multiline=False, size_hint_y=None, height=48)
        self.text_input = _StableInput(font_name=_font(), font_size='16sp', multiline=True, size_hint_y=None, height=180)
        self.node_box.add_widget(_cap('NODE ID', size='14sp', color=(1, 0, 0, 1)))
        self.node_box.add_widget(self.id_label)
        self.node_box.add_widget(_cap('CATEGORY', size='14sp', color=(1, 0, 0, 1)))
        self.node_box.add_widget(self.category_spinner)
        self.node_box.add_widget(_cap('SPEAKER', size='14sp', color=(1, 0, 0, 1)))
        self.node_box.add_widget(self.speaker_input)
        self.node_box.add_widget(_cap('TARGET', size='14sp', color=(1, 0, 0, 1)))
        self.node_box.add_widget(self.target_input)
        self.node_box.add_widget(_cap('TEXT', size='14sp', color=(1, 0, 0, 1)))
        self.node_box.add_widget(self.text_input)
        save_btn = Button(text='SAVE NODE', font_name=_font(), font_size='16sp', background_color=(0.2, 0, 0, 1), color=(1, 1, 1, 1), size_hint_y=None, height=56)
        save_btn.bind(on_press=self._save)
        self.node_box.add_widget(save_btn)
        delete_btn = Button(text='DELETE NODE', font_name=_font(), font_size='16sp', background_color=(0.2, 0, 0, 1), color=(1, 0, 0, 1), size_hint_y=None, height=56)
        delete_btn.bind(on_press=self._delete_node)
        self.node_box.add_widget(delete_btn)

        self.bp_box = BoxLayout(orientation='vertical', spacing=10, size_hint_y=None)
        self.bp_box.bind(minimum_height=self.bp_box.setter('height'))
        self.bp_title = Label(text='BOILERPLATE', font_name=_font(), font_size='14sp', color=(1, 0, 0, 1), size_hint_y=None, height=32, halign='left', valign='middle')
        self.bp_title.bind(size=lambda inst, size: setattr(inst, 'text_size', (size[0], size[1])))
        self.bp_target_spinner = Spinner(text='', values=[], font_name=_font(), font_size='16sp', size_hint_y=None, height=48)
        self.bp_target_spinner.bind(text=self._on_bp_target)
        self.bp_text_input = _StableInput(font_name=_font(), font_size='16sp', multiline=True, size_hint_y=None, height=180)
        self.bp_box.add_widget(self.bp_title)
        self.bp_box.add_widget(_cap('ABOUT', size='14sp', color=(1, 0, 0, 1)))
        self.bp_box.add_widget(self.bp_target_spinner)
        self.bp_box.add_widget(_cap('TEXT', size='14sp', color=(1, 0, 0, 1)))
        self.bp_box.add_widget(self.bp_text_input)
        save_bp = Button(text='SAVE BOILERPLATE', font_name=_font(), font_size='16sp', background_color=(0.2, 0, 0, 1), color=(1, 1, 1, 1), size_hint_y=None, height=56)
        save_bp.bind(on_press=self._save_bp)
        self.bp_box.add_widget(save_bp)

        self.gossip_box = BoxLayout(orientation='vertical', spacing=10, size_hint_y=None)
        self.gossip_box.bind(minimum_height=self.gossip_box.setter('height'))
        self.gossip_speaker_label = Label(text='-', font_name=_font(), font_size='14sp', color=(0.8, 0.8, 0.8, 1), size_hint_y=None, height=32, halign='left', valign='middle')
        self.gossip_speaker_label.bind(size=lambda inst, size: setattr(inst, 'text_size', (size[0], size[1])))
        self.gossip_target_spinner = Spinner(text='', values=[], font_name=_font(), font_size='16sp', size_hint_y=None, height=48)
        self.gossip_text_input = _StableInput(font_name=_font(), font_size='16sp', multiline=True, size_hint_y=None, height=140)
        self.gossip_clue_input = _StableInput(font_name=_font(), font_size='16sp', multiline=False, size_hint_y=None, height=48)
        self.gossip_box.add_widget(_cap('MOTIVE GOSSIP SPEAKER', size='14sp', color=(1, 0, 0, 1)))
        self.gossip_box.add_widget(self.gossip_speaker_label)
        self.gossip_box.add_widget(_cap('GOSSIP TARGET', size='14sp', color=(1, 0, 0, 1)))
        self.gossip_box.add_widget(self.gossip_target_spinner)
        self.gossip_box.add_widget(_cap('GOSSIP TEXT', size='14sp', color=(1, 0, 0, 1)))
        self.gossip_box.add_widget(self.gossip_text_input)
        self.gossip_box.add_widget(_cap('CLUE ID', size='14sp', color=(1, 0, 0, 1)))
        self.gossip_box.add_widget(self.gossip_clue_input)
        save_gossip = Button(text='SAVE GOSSIP', font_name=_font(), font_size='16sp', background_color=(0.2, 0, 0, 1), color=(1, 1, 1, 1), size_hint_y=None, height=56)
        save_gossip.bind(on_press=self._save_gossip)
        self.gossip_box.add_widget(save_gossip)
        delete_gossip = Button(text='DELETE GOSSIP', font_name=_font(), font_size='16sp', background_color=(0.2, 0, 0, 1), color=(1, 0, 0, 1), size_hint_y=None, height=56)
        delete_gossip.bind(on_press=self._delete_gossip)
        self.gossip_box.add_widget(delete_gossip)

        right.add_widget(self.node_box)
        self.add_widget(left)
        self.add_widget(right_scroll)
        self._refresh_list()
        self._load_selected()

    def _bp_data(self, key):
        bp = self.case.dialogue_boilerplate.get(key)
        if not isinstance(bp, dict):
            bp = {}
            self.case.dialogue_boilerplate[key] = bp
        if not isinstance(bp.get('about_others'), dict):
            bp['about_others'] = {}
        return bp

    def _bp_filled(self, key, kind):
        bp = self._bp_data(key)
        if kind == 'about_other':
            return any((v or '').strip() for v in bp.get('about_others', {}).values())
        return bool((bp.get(kind) or '').strip())

    def _cast_choices(self):
        return [(f"{k}: {s.name}", k) for k, s in self.case.suspects.items()]

    def _match_suspect_key(self, text):
        t = (text or '').strip().lower()
        if not t:
            return None
        for key, sus in self.case.suspects.items():
            if t == key.lower() or t == (sus.name or '').lower():
                return key
            first = (sus.name or '').split()[0].lower() if sus.name else ''
            if first and t == first:
                return key
        return None

    def _show_editor(self, kind):
        boxes = {'node': self.node_box, 'gossip': self.gossip_box, 'bp': self.bp_box}
        for k, box in boxes.items():
            if k != kind and box in self.right_box.children:
                self.right_box.remove_widget(box)
        box = boxes[kind]
        if box not in self.right_box.children:
            self.right_box.add_widget(box)

    def _right_box(self):
        return self.right_box

    def _refresh_list(self):
        self.list_box.clear_widgets()
        for key, sus in self.case.suspects.items():
            first = ((sus.name or key).split() or [key])[0]
            hdr = Label(text=first + (" [KILLER]" if key == self.case.killer_key else ''),
                        font_name=_font(), font_size='15sp', color=(1, 0, 0, 1),
                        size_hint_y=None, height=34, halign='left', valign='middle')
            hdr.bind(size=lambda inst, size: setattr(inst, 'text_size', (size[0], size[1])))
            self.list_box.add_widget(hdr)
            for kind, label in self.BP_KINDS:
                mark = ' *' if self._bp_filled(key, kind) else ''
                b = Button(text=f"  {label}{mark}", font_name=_font(), font_size='14sp',
                           background_color=(0.06, 0.16, 0.1, 1) if (self.selected_kind == 'bp' and self.bp_speaker == key and self.bp_kind == kind) else (0.08, 0.14, 0.1, 1),
                           color=(0.95, 0.93, 0.86, 1), size_hint_y=None, height=42)
                b.bind(on_press=lambda inst, k=key, kd=kind: self._select_bp(k, kd))
                self.list_box.add_widget(b)
            for node in self.case.dialogue_nodes:
                if self._match_suspect_key(node.speaker) == key:
                    btn = Button(text=f"  {node.node_id} {node.category}", font_name=_font(), font_size='14sp',
                                 background_color=(0.16, 0.06, 0.06, 1) if (self.selected_kind == 'node' and node.node_id == self.selected_id) else (0.1, 0.1, 0.1, 1),
                                 color=(0.95, 0.93, 0.86, 1), size_hint_y=None, height=44)
                    btn.bind(on_press=lambda inst, nid=node.node_id: self._select(nid))
                    self.list_box.add_widget(btn)
            gossip = self.case.MOTIVE_GOSSIP.get(key)
            if gossip:
                target_key, _text, _clue = gossip
                target_name = self.case.suspects[target_key].name if target_key in self.case.suspects else target_key
                glabel = f"  MOTIVE GOSSIP -> {target_name}"
            else:
                glabel = "  + MOTIVE GOSSIP"
            gbtn = Button(text=glabel, font_name=_font(), font_size='14sp',
                          background_color=(0.16, 0.16, 0.06, 1) if (self.selected_kind == 'gossip' and self.selected_gossip == key) else (0.08, 0.08, 0.08, 1),
                          color=(0.95, 0.93, 0.86, 1), size_hint_y=None, height=44)
            gbtn.bind(on_press=lambda inst, k=key: self._select_gossip(k))
            self.list_box.add_widget(gbtn)
        unassigned = [n for n in self.case.dialogue_nodes if self._match_suspect_key(n.speaker) is None]
        if unassigned:
            hdr = Label(text='UNASSIGNED', font_name=_font(), font_size='15sp', color=(1, 0, 0, 1),
                        size_hint_y=None, height=34, halign='left', valign='middle')
            hdr.bind(size=lambda inst, size: setattr(inst, 'text_size', (size[0], size[1])))
            self.list_box.add_widget(hdr)
            for node in unassigned:
                btn = Button(text=f"  {node.node_id} {node.category}", font_name=_font(), font_size='14sp',
                             background_color=(0.1, 0.1, 0.1, 1), color=(0.95, 0.93, 0.86, 1), size_hint_y=None, height=44)
                btn.bind(on_press=lambda inst, nid=node.node_id: self._select(nid))
                self.list_box.add_widget(btn)

    def _bp_targets(self, key):
        sus = self.case.suspects.get(key)
        out = []
        for b in (getattr(sus, 'bonds', []) or []):
            t = (b.get('target') or '').strip()
            if t and t in self.case.suspects and t != key and t not in out:
                out.append(t)
        for t in (self.case.dialogue_boilerplate.get(key, {}) or {}).get('about_others', {}).keys():
            if t in self.case.suspects and t != key and t not in out:
                out.append(t)
        return out

    def _select_bp(self, key, kind):
        self.selected_kind = 'bp'
        self.bp_speaker = key
        self.bp_kind = kind
        self._loading = True
        sus = self.case.suspects.get(key)
        name = (sus.name if sus else key).split()[0] if sus else key
        label = dict(self.BP_KINDS).get(kind, kind)
        self.bp_title.text = f"{label.upper()} — {name}"
        if kind == 'about_other':
            targets = self._bp_targets(key)
            self.bp_target_spinner.values = targets if targets else ['']
        self._loading = False
        if kind == 'about_other':
            targets = self._bp_targets(key)
            self.bp_target_spinner.disabled = False
            self.bp_target_spinner.text = targets[0] if targets else ''
            self._on_bp_target(self.bp_target_spinner, self.bp_target_spinner.text)
        else:
            self.bp_target_spinner.disabled = True
            self.bp_text_input.text = (self._bp_data(key).get(kind) or '')
        self._show_editor('bp')
        self._refresh_list()

    def _on_bp_target(self, spinner, text):
        if self._loading:
            return
        if self.bp_kind != 'about_other' or not self.bp_speaker:
            return
        t = text.strip()
        bp = self._bp_data(self.bp_speaker)
        self.bp_text_input.text = bp.get('about_others', {}).get(t, '')

    def _save_bp(self, instance):
        key = self.bp_speaker
        if not key:
            return
        bp = self._bp_data(key)
        txt = self.bp_text_input.text.strip()
        if self.bp_kind == 'about_other':
            t = self.bp_target_spinner.text.strip()
            if t:
                bp['about_others'][t] = txt
        else:
            bp[self.bp_kind] = txt
        self._refresh_list()

    def _select(self, node_id):
        self.selected_kind = 'node'
        self.selected_id = node_id
        self._load_selected()
        self._refresh_list()

    def _select_gossip(self, key):
        self.selected_kind = 'gossip'
        self.selected_gossip = key
        choices = self._cast_choices()
        self.gossip_target_spinner.values = [lbl for lbl, _ in choices]
        sus = self.case.suspects.get(key)
        self.gossip_speaker_label.text = f"{key}: {sus.name}" if sus else str(key)
        gossip = self.case.MOTIVE_GOSSIP.get(key)
        if gossip:
            target_key, text, clue = gossip
            target_label = next((lbl for lbl, k in choices if k == target_key), choices[0][0] if choices else '')
            self.gossip_target_spinner.text = target_label
            self.gossip_text_input.text = text or ''
            self.gossip_clue_input.text = clue or ''
        else:
            others = [lbl for lbl, k in choices if k != key]
            self.gossip_target_spinner.text = others[0] if others else (choices[0][0] if choices else '')
            self.gossip_text_input.text = ''
            self.gossip_clue_input.text = ''
        self._show_editor('gossip')
        self._refresh_list()

    def _load_selected(self):
        node = next((n for n in self.case.dialogue_nodes if n.node_id == self.selected_id), None)
        if not node:
            self._show_editor('node')
            return
        self.id_label.text = node.node_id
        self.category_spinner.text = node.category
        self.speaker_input.text = node.speaker
        self.target_input.text = node.target
        self.text_input.text = node.text
        self._show_editor('node')

    def _save(self, instance):
        node = next((n for n in self.case.dialogue_nodes if n.node_id == self.selected_id), None)
        if not node:
            return
        node.category = self.category_spinner.text
        node.speaker = self.speaker_input.text.strip()
        node.target = self.target_input.text.strip()
        node.text = self.text_input.text.strip()
        self._refresh_list()

    def _save_gossip(self, instance):
        key = self.selected_gossip
        if not key:
            return
        choices = self._cast_choices()
        target_key = next((k for lbl, k in choices if lbl == self.gossip_target_spinner.text), '')
        text = self.gossip_text_input.text.strip()
        clue = self.gossip_clue_input.text.strip()
        if text or clue:
            self.case.MOTIVE_GOSSIP[key] = (target_key, text, clue)
        else:
            self.case.MOTIVE_GOSSIP.pop(key, None)
        self._select_gossip(key)

    def _delete_gossip(self, instance):
        key = self.selected_gossip
        if not key:
            return
        self.case.MOTIVE_GOSSIP.pop(key, None)
        self._select_gossip(key)

    def _add_node(self, instance):
        idx = len(self.case.dialogue_nodes) + 1
        node_id = f"DLG-{idx:02d}"
        speaker = ''
        if self.selected_kind == 'gossip' and self.selected_gossip:
            speaker = self.selected_gossip
        elif self.selected_kind == 'bp' and self.bp_speaker:
            speaker = self.bp_speaker
        self.case.dialogue_nodes.append(DialogueNode(node_id=node_id, category='introduction', speaker=speaker, target='', text=''))
        self.selected_kind = 'node'
        self.selected_id = node_id
        self._refresh_list()
        self._load_selected()

    def _delete_node(self, instance):
        self.case.dialogue_nodes = [n for n in self.case.dialogue_nodes if n.node_id != self.selected_id]
        self.selected_id = self.case.dialogue_nodes[0].node_id if self.case.dialogue_nodes else None
        self.selected_kind = 'node'
        self._refresh_list()
        self._load_selected()


class EventsEditorPanel(BoxLayout):
    EVENT_TYPES = ['BLACKOUT', 'UNEXPECTED_VISITOR', 'DECOMPRESSION', 'CONFESSION', 'SUSPECT_ESCAPE', 'LOCKDOWN']
    TRIGGERS = ['ROOM_ENTRY', 'EVIDENCE_FOUND', 'MINUTE', 'ACCUSATION', 'MANUAL']

    def __init__(self, case, **kwargs):
        super().__init__(orientation='horizontal', spacing=8, **kwargs)
        self.case = case
        self.selected_id = case.special_events[0].event_id if case.special_events else None

        left = BoxLayout(orientation='vertical', size_hint_x=0.34, spacing=8)
        header = _make_header('EVENTS', self._add_event)
        self.layout_blocks = [('header', header)]

        self.list_box = BoxLayout(orientation='vertical', spacing=2, size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter('height'))
        scroll = _scroll_view(size_hint=(1, 1))
        scroll.add_widget(self.list_box)
        left.add_widget(scroll)

        right = BoxLayout(orientation='vertical', spacing=6, padding=[10, 0, 0, 0])
        self.id_label = _cap('-', size='14sp', color=(0.8, 0.8, 0.8, 1))
        self.type_spinner = Spinner(text='BLACKOUT', values=self.EVENT_TYPES, font_name=_font(), font_size='16sp', size_hint_y=None, height=48)
        self.mode_spinner = Spinner(text='free', values=['free', 'scripted'], font_name=_font(), font_size='16sp', size_hint_y=None, height=48)
        self.trigger_spinner = Spinner(text='ROOM_ENTRY', values=self.TRIGGERS, font_name=_font(), font_size='16sp', size_hint_y=None, height=48)
        self.prose_input = _StableInput(font_name=_font(), font_size='16sp', multiline=True, size_hint_y=None, height=160)

        right.add_widget(_cap('EVENT ID', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.id_label)
        right.add_widget(_cap('TYPE', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.type_spinner)
        right.add_widget(_cap('TRIGGER MODE', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.mode_spinner)
        right.add_widget(_cap('TRIGGER', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.trigger_spinner)
        right.add_widget(_cap('PROSE', size='14sp', color=(1, 0, 0, 1)))
        right.add_widget(self.prose_input)

        save_btn = Button(text='SAVE EVENT', font_name=_font(), font_size='16sp', background_color=(0.2, 0, 0, 1), color=(1, 1, 1, 1), size_hint_y=None, height=56)
        save_btn.bind(on_press=self._save)
        right.add_widget(save_btn)

        delete_btn = Button(text='DELETE EVENT', font_name=_font(), font_size='16sp', background_color=(0.2, 0, 0, 1), color=(1, 0, 0, 1), size_hint_y=None, height=56)
        delete_btn.bind(on_press=self._delete_event)
        right.add_widget(delete_btn)

        self.add_widget(left)
        self.add_widget(right)
        self._refresh_list()
        self._load_selected()

    def _refresh_list(self):
        self.list_box.clear_widgets()
        for event in self.case.special_events:
            btn = Button(text=f"{event.event_id} {event.event_type}", font_name=_font(), font_size='15sp',
                         background_color=(0.1, 0.1, 0.1, 1), color=(0.95, 0.93, 0.86, 1), size_hint_y=None, height=48)
            btn.bind(on_press=lambda inst, eid=event.event_id: self._select(eid))
            self.list_box.add_widget(btn)

    def _select(self, event_id):
        self.selected_id = event_id
        self._load_selected()
        self._refresh_list()

    def _load_selected(self):
        event = next((e for e in self.case.special_events if e.event_id == self.selected_id), None)
        if not event:
            return
        self.id_label.text = event.event_id
        self.type_spinner.text = event.event_type
        self.mode_spinner.text = event.trigger_mode
        self.trigger_spinner.text = event.trigger if event.trigger else 'ROOM_ENTRY'
        self.prose_input.text = event.prose

    def _save(self, instance):
        event = next((e for e in self.case.special_events if e.event_id == self.selected_id), None)
        if not event:
            return
        event.event_type = self.type_spinner.text
        event.trigger_mode = self.mode_spinner.text
        event.trigger = self.trigger_spinner.text
        event.prose = self.prose_input.text.strip()
        self._refresh_list()

    def _add_event(self, instance):
        if len(self.case.special_events) >= self.case.event_limit:
            return
        idx = len(self.case.special_events) + 1
        event_id = f"EV-{idx:02d}"
        self.case.special_events.append(SpecialEvent(event_id=event_id, event_type='BLACKOUT', trigger_mode='free', trigger='ROOM_ENTRY', prose=''))
        self.selected_id = event_id
        self._refresh_list()
        self._load_selected()

    def _delete_event(self, instance):
        self.case.special_events = [e for e in self.case.special_events if e.event_id != self.selected_id]
        self.selected_id = self.case.special_events[0].event_id if self.case.special_events else None
        self._refresh_list()
        self._load_selected()


class MetaEditorPanel(BoxLayout):
    def __init__(self, case, **kwargs):
        super().__init__(orientation='vertical', spacing=8, padding=[10, 0, 0, 0], **kwargs)
        self.case = case
        self.case_id_input = _StableInput(font_name=_font(), font_size='16sp', multiline=False, size_hint_y=None, height=56)
        self.title_input = _StableInput(font_name=_font(), font_size='16sp', multiline=False, size_hint_y=None, height=56)
        self.location_set_input = _StableInput(font_name=_font(), font_size='16sp', multiline=False, size_hint_y=None, height=56)
        self.required_input = _StableInput(font_name=_font(), font_size='16sp', multiline=False, size_hint_y=None, height=56)
        self.victim_name_input = _StableInput(font_name=_font(), font_size='16sp', multiline=False, size_hint_y=None, height=56)
        self.victim_desc_input = _StableInput(font_name=_font(), font_size='16sp', multiline=True, size_hint_y=None, height=160)

        self.add_widget(_cap('CASE ID', size='14sp', color=(1, 0, 0, 1)))
        self.add_widget(self.case_id_input)
        self.add_widget(_cap('TITLE', size='14sp', color=(1, 0, 0, 1)))
        self.add_widget(self.title_input)
        self.add_widget(_cap('AREA / LOCATION SET', size='14sp', color=(1, 0, 0, 1)))
        self.add_widget(self.location_set_input)
        self.add_widget(_cap('REQUIRED INCRIMINATING', size='14sp', color=(1, 0, 0, 1)))
        self.add_widget(self.required_input)
        self.add_widget(_cap('VICTIM NAME', size='14sp', color=(1, 0, 0, 1)))
        self.add_widget(self.victim_name_input)
        self.add_widget(_cap('VICTIM DESCRIPTION', size='14sp', color=(1, 0, 0, 1)))
        self.add_widget(self.victim_desc_input)

        save_btn = Button(text='SAVE META', font_name=_font(), font_size='16sp', background_color=(0.2, 0, 0, 1), color=(1, 1, 1, 1), size_hint_y=None, height=56)
        save_btn.bind(on_press=self._save)
        self.add_widget(save_btn)
        self._load()

    def _load(self):
        self.case_id_input.text = self.case.case_id or ""
        self.title_input.text = self.case.title or ""
        self.location_set_input.text = self.case.location_set or ""
        self.required_input.text = str(self.case.required_incriminating)
        if self.case.victim:
            self.victim_name_input.text = self.case.victim.name or ""
            self.victim_desc_input.text = self.case.victim.description or ""
        else:
            self.victim_name_input.text = ""
            self.victim_desc_input.text = ""

    def _save(self, instance):
        self.case.case_id = self.case_id_input.text.strip()
        self.case.title = self.title_input.text.strip()
        self.case.location_set = self.location_set_input.text.strip()
        try:
            self.case.required_incriminating = int(self.required_input.text.strip())
        except Exception:
            pass
        if not self.case.victim:
            self.case.victim = Victim()
        self.case.victim.name = self.victim_name_input.text.strip()
        self.case.victim.description = self.victim_desc_input.text.strip()


class ImportPanel(BoxLayout):
    def __init__(self, case, **kwargs):
        super().__init__(orientation='vertical', spacing=8, padding=[10, 0, 0, 0], **kwargs)
        self.case = case
        self.json_input = _StableInput(font_name=_font(), font_size='14sp', multiline=True, size_hint_y=None, height=320,
                                    background_color=(0.08, 0.08, 0.08, 1), foreground_color=(0.95, 0.93, 0.86, 1))
        self.result_label = Label(text='Paste JSON and run validation.', font_name=_font(), font_size='14sp',
                                  color=(0.8, 0.8, 0.8, 1), halign='left', valign='top', size_hint_y=None, height=160)
        self.result_label.bind(width=lambda inst, w: setattr(inst, 'text_size', (w, None)))

        validate_btn = Button(text='VALIDATE IMPORT', font_name=_font(), font_size='16sp',
                              background_color=(0.2, 0, 0, 1), color=(1, 1, 1, 1), size_hint_y=None, height=56)
        validate_btn.bind(on_press=self._validate)

        actions = BoxLayout(orientation='vertical', spacing=10)
        actions.add_widget(validate_btn)
        actions.add_widget(self.result_label)
        self.layout_blocks = [('actions', actions)]

        self.add_widget(_cap('PASTE JSON', size='14sp', color=(1, 0, 0, 1)))
        self.add_widget(self.json_input)

    def _validate(self, instance):
        raw = self.json_input.text.strip()
        if not raw:
            self.result_label.text = '[X] Paste JSON first'
            self.result_label.color = (1, 0, 0, 1)
            return
        ok, msg = validate_import(raw)
        self.result_label.text = ('[OK] ' if ok else '[X] ') + msg
        self.result_label.color = (0.8, 0.8, 0.8, 1) if ok else (1, 0, 0, 1)


class NotepadPanel(BoxLayout):
    def __init__(self, case, **kwargs):
        super().__init__(orientation='vertical', spacing=8, padding=[16, 0, 16, 16], **kwargs)
        self.case = case

        def center(text, color, fs='16sp', height=30, halign='center'):
            lbl = Label(text=text, font_name=_font(), font_size=fs, color=color,
                        halign=halign, valign='middle', size_hint_y=None, height=height)
            lbl.bind(size=lambda inst, s: setattr(inst, 'text_size', (s[0], s[1])))
            return lbl

        notepad_title = center('NOTEPAD', (1, 0, 0, 1), '20sp', 46)

        clues_box = BoxLayout(orientation='vertical', spacing=7, size_hint_y=None, padding=[6, 4, 6, 4])
        clues_box.bind(minimum_height=clues_box.setter('height'))
        clues_box.add_widget(center('CLUES', (1, 0, 0, 1), '16sp', 34))
        clue_count = 0
        for item in case.items.values():
            if item.item_type == 'clue':
                clues_box.add_widget(center(f"- {item.display_name}", (0.95, 0.93, 0.86, 1), '14sp', 32))
                clue_count += 1
        if clue_count == 0:
            clues_box.add_widget(center('No clues.', (0.5, 0.5, 0.5, 1), '14sp', 32))
        clues_scroll = _scroll_view(size_hint=(1, 1), do_scroll_x=False)
        clues_scroll.add_widget(clues_box)

        evidence_box = BoxLayout(orientation='vertical', spacing=7, size_hint_y=None, padding=[6, 4, 6, 4])
        evidence_box.bind(minimum_height=evidence_box.setter('height'))
        evidence_box.add_widget(center('EVIDENCE', (1, 0, 0, 1), '16sp', 34))
        for suspect in case.suspects.values():
            evidence_box.add_widget(center(suspect.name, (1, 0, 0, 1), '15sp', 32))
            ev_count = 0
            for item in case.items.values():
                if item.item_type != 'evidence':
                    continue
                if suspect.name in item.implicates:
                    evidence_box.add_widget(center(f"  - {item.display_name} [IMPLICATES]", (0.95, 0.93, 0.86, 1), '14sp', 32))
                    ev_count += 1
                elif suspect.name in item.exonerates:
                    evidence_box.add_widget(center(f"  - {item.display_name} [EXONERATES]", (0.95, 0.93, 0.86, 1), '14sp', 32))
                    ev_count += 1
            if ev_count == 0:
                evidence_box.add_widget(center('  (no evidence)', (0.5, 0.5, 0.5, 1), '14sp', 32))
        evidence_scroll = _scroll_view(size_hint=(1, 1), do_scroll_x=False)
        evidence_scroll.add_widget(evidence_box)

        self.layout_blocks = [
            ('notepad_title', notepad_title),
            ('clues', clues_scroll),
            ('evidence', evidence_scroll),
        ]


class VerifyPanel(BoxLayout):
    def __init__(self, case, **kwargs):
        super().__init__(orientation='vertical', spacing=8, **kwargs)
        self.case = case
        self.results_box = BoxLayout(orientation='vertical', spacing=7, size_hint_y=None)
        self.results_box.bind(minimum_height=self.results_box.setter('height'))
        scroll = _scroll_view(size_hint=(1, 1))
        scroll.add_widget(self.results_box)
        self.add_widget(scroll)

        run_btn = Button(text='RUN VERIFICATION', font_name=_font(), font_size='16sp',
                         background_color=(0.2, 0, 0, 1), color=(1, 1, 1, 1), size_hint_y=None, height=58)
        run_btn.bind(on_press=self._run)

        self.promote_btn = Button(text='SAVE VERIFIED', font_name=_font(), font_size='16sp',
                                  background_color=(0.2, 0, 0, 1), color=(1, 1, 1, 1),
                                  disabled=True, size_hint_y=None, height=58)
        self.promote_btn.bind(on_press=self._save_verified)

        actions = BoxLayout(orientation='vertical', spacing=10)
        actions.add_widget(run_btn)
        actions.add_widget(self.promote_btn)
        self.layout_blocks = [('actions', actions)]

        self._run()

    def _run(self, instance=None):
        self.results_box.clear_widgets()
        results = verify_gates(self.case)
        all_ok = all(r['ok'] for r in results)
        self.promote_btn.disabled = not all_ok
        for r in results:
            status = '[OK]' if r['ok'] else '[X]'
            color = (0.8, 0.8, 0.8, 1) if r['ok'] else (1, 0, 0, 1)
            text = f"{status} {r['gate']}"
            if r.get('error'):
                text += f"\n    {r['error']}"
            if r.get('convictable'):
                names = ', '.join(self.case.suspects[k].name for k in r['convictable'])
                text += f"\n    Convictable: {names}"
            lbl = Label(text=text, font_name=_font(), font_size='14sp', color=color,
                        halign='left', valign='top', size_hint_y=None)
            lbl.bind(width=lambda inst, w: setattr(inst, 'text_size', (w, None)))
            lbl.bind(texture_size=lambda inst, size: setattr(inst, 'height', size[1] + 14))
            self.results_box.add_widget(lbl)

    def _save_verified(self, instance):
        app = App.get_running_app()
        out = Path(app.user_data_dir) / 'verified'
        out.mkdir(parents=True, exist_ok=True)
        path = out / 'workshop_case.json'
        try:
            path.write_text(json.dumps(self.case.to_dict(), indent=2))
            self.promote_btn.text = 'SAVED VERIFIED'
        except Exception as e:
            self.promote_btn.text = f'SAVE FAILED: {e}'


FlavorEditorScreen = None
ImportScreen = None