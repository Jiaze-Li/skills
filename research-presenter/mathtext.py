#!/usr/bin/env python3
"""Text markup for slides, and the one definition of "this is math".

Markup (used by every slide_builder text call):
    plain words            Arial
    $E_x$                  native editable equation, written in a LaTeX subset
    **bold**               bold
    {orange|text}          palette colour (tokens.COLORS); may contain $math$ and **bold**
    `T = 300 K`            literal: skip the typed-math check for this fragment
    newline                new paragraph

LaTeX subset: _ ^ {} \\frac \\sqrt \\hat \\bar \\vec \\mathbf \\mathrm \\text \\left( \\right) \\int \\sum
(with limits), Greek, relations and operators in SYMBOLS, functions in FUNCTIONS. Unicode symbols
(ω, ∂, ≈) work as typed. An unknown command is an error, never printed as text.

typed_math(text) returns the fragments of plain text that should have been $math$. slide_builder
refuses them and audit_deck reports them, so both always agree.
"""
import re

import equation_builder as eb
import tokens

GREEK = {n: c for n, c in zip(
    'alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi pi rho sigma tau upsilon phi chi psi omega'.split(),
    'αβγδεζηθικλμνξπρστυφχψω')}
GREEK.update(varepsilon='ε', varphi='φ', Gamma='Γ', Delta='Δ', Theta='Θ', Lambda='Λ', Xi='Ξ', Pi='Π',
             Sigma='Σ', Phi='Φ', Psi='Ψ', Omega='Ω')
SYMBOLS = {
    'partial': '∂', 'nabla': '∇', 'hbar': 'ħ', 'infty': '∞', 'propto': '∝', 'approx': '≈', 'sim': '~', 'simeq': '≃',
    'equiv': '≡', 'neq': '≠', 'leq': '≤', 'geq': '≥', 'll': '≪', 'gg': '≫', 'pm': '±', 'mp': '∓', 'times': '×',
    'cdot': '·', 'cdots': '⋯', 'ldots': '…', 'to': '→', 'rightarrow': '→', 'Rightarrow': '⇒', 'langle': '⟨',
    'rangle': '⟩', 'parallel': '∥', 'perp': '⊥', 'otimes': '⊗', 'uparrow': '↑', 'downarrow': '↓', 'in': '∈',
    'prime': '′', 'circ': '°', '%': '%', '{': '{', '}': '}', ',': '\u2009', ';': '\u2005', ' ': ' ', 'quad': '\u2003',
}
FUNCTIONS = set('sin cos tan cot sec csc sinh cosh tanh coth sech exp ln log max min det Tr Re Im'.split())


# ---------------------------------------------------------------- LaTeX subset -> equation nodes
_TOK = re.compile(r'\\([A-Za-z]+|.)|(\s+)|(.)', re.S)


def _tokenize(src):
    return [('cmd', m[1]) if m[1] else ('sp', ' ') if m[2] else ('ch', m[3]) for m in _TOK.finditer(src)]


class _Parser:
    def __init__(self, src):
        self.src, self.toks, self.i = src, _tokenize(src), 0

    def fail(self, why):
        raise ValueError(f'cannot parse ${self.src}$: {why}')

    def peek(self):
        while self.i < len(self.toks) and self.toks[self.i][0] == 'sp':
            self.i += 1
        return self.toks[self.i] if self.i < len(self.toks) else None

    def next(self):
        t = self.peek()
        if t is None:
            self.fail('unexpected end')
        self.i += 1
        return t

    def arg(self):
        """One argument: a {group} or a single atom."""
        if self.peek() == ('ch', '{'):
            self.i += 1
            return self.wrap(self.sequence(('ch', '}')))
        return self.atom()

    @staticmethod
    def wrap(nodes):
        return nodes[0] if len(nodes) == 1 else eb.group(*nodes)

    def raw(self):
        """The verbatim text of a {group}, for \\text and \\mathrm."""
        if self.next() != ('ch', '{'):
            self.fail('expected {')
        out = ''
        while True:
            if self.i >= len(self.toks):
                self.fail('missing }')
            kind, v = self.toks[self.i]
            self.i += 1
            if (kind, v) == ('ch', '}'):
                return out
            out += GREEK.get(v) or SYMBOLS.get(v) or self.fail(f'\\{v} inside text') if kind == 'cmd' else v

    def sequence(self, end=None):
        out = []
        while True:
            t = self.peek()
            if t is None:
                if end is not None:
                    self.fail(f'missing {end[1]}')
                break
            if t == end:
                self.i += 1
                break
            if t == ('ch', '}'):
                self.fail('unmatched }')
            out.append(self.scripted())
        if not out:
            self.fail('empty expression')
        return out

    def scripts(self):
        lo = hi = None
        while self.peek() in (('ch', '_'), ('ch', '^'), ('ch', "'")):
            k = self.next()[1]
            if k == '_':
                lo = self.arg() if lo is None else self.fail('double subscript')
            else:
                new = eb.op('′') if k == "'" else self.arg()
                hi = new if hi is None else self.fail('double superscript')
        return lo, hi

    def scripted(self):
        t = self.peek()
        if t in (('cmd', 'int'), ('cmd', 'sum')):
            self.i += 1
            lo, hi = self.scripts()
            body = []
            while self.peek() not in (None, ('ch', '}'), ('ch', '='), ('cmd', 'right')):
                body.append(self.scripted())
            if not body:
                self.fail(f'\\{t[1]} needs a body')
            make = eb.integral if t[1] == 'int' else eb.summation
            return make(self.wrap(body), lower=lo, upper=hi)
        base = self.atom()
        lo, hi = self.scripts()
        if lo is not None and hi is not None:
            return eb.subsup(base, lo, hi)
        return eb.sub(base, lo) if lo is not None else eb.sup(base, hi) if hi is not None else base

    def atom(self):
        kind, v = self.next()
        if kind == 'ch':
            if v == '{':
                return self.wrap(self.sequence(('ch', '}')))
            if v in '_^':
                self.fail(f'{v} without a base')
            if v.isdigit():
                while self.i < len(self.toks) and self.toks[self.i][0] == 'ch' and re.match(r'[\d.]', self.toks[self.i][1]):
                    v += self.toks[self.i][1]
                    self.i += 1
                return eb.op(v)
            return eb.r(v) if v.isalpha() and v != 'ħ' else eb.op('−' if v == '-' else v)
        if v in GREEK:
            return eb.r(GREEK[v]) if v[0].islower() else eb.op(GREEK[v])
        if v in SYMBOLS:
            return eb.op(SYMBOLS[v])
        if v in FUNCTIONS:
            return eb.op(v)
        if v == 'frac':
            return eb.frac(self.arg(), self.arg())
        if v == 'sqrt':
            return eb.sqrt(self.arg())
        if v == 'hat':
            return eb.hat(self.arg())
        if v == 'bar':
            return eb.bar(self.arg())
        if v == 'vec':
            return eb.vec_arrow(self.arg())
        if v == 'mathbf':
            return eb.vec(self.raw())
        if v in ('mathrm', 'text'):
            return eb.op(self.raw())
        if v == 'left':
            beg = self.next()[1]
            body = []
            while self.peek() != ('cmd', 'right'):
                body.append(self.scripted())
            self.i += 1
            return eb.delim(*body, beg=SYMBOLS.get(beg, beg), end=(lambda e: SYMBOLS.get(e, e))(self.next()[1]))
        self.fail(f'unknown command \\{v}')


def parse_latex(src):
    """Equation nodes for one $...$ body."""
    return _Parser(src).sequence()


# ---------------------------------------------------------------- slide markup
_MARK = re.compile(r'\$((?:\\.|[^$\\])+)\$|(\*\*)|\{([a-z_]+)\||(\})|`([^`]*)`')


def parse_markup(text, check=True):
    """Paragraphs of segments: ('text', str, bold, colour) or ('math', nodes, bold, colour)."""
    paragraphs = []
    for line in str(text).split('\n'):
        segs, bold, colour, pos = [], False, [], 0

        def plain(s, verbatim=False):
            if not s:
                return
            if check and not verbatim:
                bad = typed_math(s)
                if bad:
                    raise ValueError(f'math typed as text: {bad} in {line!r}; write it as $...$ '
                                     '(or `...` if it really is plain text)')
            segs.append(('text', s, bold, colour[-1] if colour else None))
        for m in _MARK.finditer(line):
            if m[4] and not colour:            # a lone } is ordinary text
                continue
            plain(line[pos:m.start()])
            pos = m.end()
            if m[1]:
                segs.append(('math', parse_latex(m[1]), bold, colour[-1] if colour else None))
            elif m[2]:
                bold = not bold
            elif m[3]:
                if m[3] not in tokens.COLORS:
                    raise ValueError(f'unknown colour {m[3]!r}; choose from {sorted(tokens.COLORS)}')
                colour.append(m[3])
            elif m[4]:
                colour.pop()
            else:
                plain(m[5], verbatim=True)
        plain(line[pos:])
        if bold or colour:
            raise ValueError(f'unclosed ** or {{colour|...}} in {line!r}')
        if '$' in ''.join(s[1] for s in segs if s[0] == 'text'):
            raise ValueError(f'unmatched $ in {line!r}')
        paragraphs.append(segs)
    return paragraphs


# ---------------------------------------------------------------- "should this have been math?"
_ELEMENTS = ('H|He|Li|Be|B|C|N|O|F|Ne|Na|Mg|Al|Si|P|S|Cl|Ar|K|Ca|Sc|Ti|V|Cr|Mn|Fe|Co|Ni|Cu|Zn|Ga|Ge|As|Se|Br|Kr|Rb|Sr|Y|Zr|'
             'Nb|Mo|Tc|Ru|Rh|Pd|Ag|Cd|In|Sn|Sb|Te|I|Xe|Cs|Ba|La|Ce|Pr|Nd|Sm|Eu|Gd|Tb|Dy|Ho|Er|Tm|Yb|Lu|Hf|Ta|W|Re|Os|Ir|Pt|Au|'
             'Hg|Tl|Pb|Bi|Th|U')
_FORMULA = re.compile(r'(?<![A-Za-z])(?:(?:%s)[₀-₉.₊₋ₓ]*){2,}(?![a-z])|(?<![A-Za-z])[HNO]₂(?![A-Za-z])' % _ELEMENTS)
_UNIT = r'(?:[numkMGTcfp]?(?:m|s|V|A|T|K|J|W|Hz|Oe|Pa|S|C|F|N|H|g|eV)|µm|μm|Å|°|kΩ|MΩ|[mμµ]?Ω)'
_UNIT_EXPR = re.compile(                       # 5 μΩ cm, 10 A/cm², A·m, 3 S cm⁻¹
    r'(?:(?<=\d)(?<![A-Za-z]\d)|(?<=\d )|(?<=[/(\[]))%s(?:[ ·/]?%s)*[⁺⁻⁰¹²³⁴-⁹]*(?:[ ·/]%s[⁺⁻⁰¹²³⁴-⁹]*)*(?![A-Za-zα-ω])' % (_UNIT, _UNIT, _UNIT)
    + r'|(?<![A-Za-z])%s[·/]%s[⁺⁻⁰¹²³⁴-⁹]*(?![A-Za-zα-ω])' % (_UNIT, _UNIT)
    + r'|(?<![A-Za-z])[mμµn][mΩVAWTs](?![A-Za-zα-ω])')
_PHASE = re.compile(r'(?<![A-Za-zα-ω])[αβγδεκ][-‑–](?=[A-Z])')     # α-W, β-Ga₂O₃
_TYPED = re.compile('|'.join((
    r'[A-Za-zα-ωΑ-Ω]_\{?[A-Za-z0-9]+(?![A-Za-z0-9_/])',              # E_x
    r'[A-Za-z0-9)\]]\^[({A-Za-z0-9+−-]+',                            # I^3, 10^-2
    r'[A-Za-z0-9)\]]?[⁰¹²³⁴-⁹⁺⁻⁽⁾ⁿ₀-₉₊₋ₐ-ₜ]+',                          # R², 10²⁰
    r'(?<![A-Za-z0-9])[A-Za-z]{0,3}[α-ωΑ-Ωħℏ∫∑∂∇∝∞√∥⊥⊗⟨⟩\U0001D400-\U0001D7FF][A-Za-z0-9]*',
    r'(?<![A-Za-z0-9_.])(?:t2g|eg|EF|pz|px\+y|k·p|[fEVITHkTMR]0)(?![A-Za-z0-9_.])',
    r'(?<![A-Za-z0-9.])(?<!\d )[A-Za-z][A-Za-z0-9]{0,2}(?<![a-z][a-z][a-z])\s?[=∝∼](?!=)',   # E =, V3w =
    r'(?<![A-Za-z0-9.’\'])(?<!\d )(?!I |a |A )[A-Za-z]\s?[≈≃~<>≤≥]\s?[-−+]?[\dA-Za-z]',       # T < 50
    r'\\[A-Za-z]+',
    r'\b(?:hbar|tau|omega|sigma|Omega|epsilon)\b',
)))
_PATHLIKE = re.compile(r'\S*(?:[A-Za-z0-9]+_){1,}[A-Za-z0-9]+\.[A-Za-z0-9]+|\S+/\S+_\S+')


def typed_math(text):
    """Fragments of plain text that need $...$; formulas (SrTiO₃), units (cm⁻³) and phases (β-W) are fine."""
    masked = text
    for rx in (_PATHLIKE, _PHASE, _FORMULA, _UNIT_EXPR):
        masked = rx.sub(lambda m: '\x00' * len(m[0]), masked)
    return [text[m.start():m.end()].strip() for m in _TYPED.finditer(masked)]


if __name__ == '__main__':
    print(__doc__.strip())
