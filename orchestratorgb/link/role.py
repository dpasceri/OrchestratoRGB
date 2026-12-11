"""How this PC is used: on its own, or with others, as the master or as a slave.

The install asks whether this PC is on its own or one of several; on its own, it goes on,
and one of several is the master or a slave. The master sets its own PIN of six digits,
and a slave is asked for it. The master's owner may see the PIN again afterwards.

    python3 -m orchestratorgb.link.role              ask the questions
    python3 -m orchestratorgb.link.role show         say how this PC is set up
    python3 -m orchestratorgb.link.role pin          on the master: say its PIN again (pin --new: change it)
    python3 -m orchestratorgb.link.role pair         on the master: open pair mode, for ten minutes
    python3 -m orchestratorgb.link.role unlock       on the master: clear the wait that wrong tries brought

Without the questions, for an installer or an agent:

    python3 -m orchestratorgb.link.role --single
    python3 -m orchestratorgb.link.role --master [--pin DIGITS]
    python3 -m orchestratorgb.link.role --slave --pin DIGITS [--master-address ADDRESS] [--bind ADDRESS]

What each does to the network: on its own, nothing; this file then starts nothing and
nothing listens. The master keeps its PIN (pair.set_pin) and does nothing about pairing
until its owner opens pair mode: for ten minutes it then looks for a waiting slave and
calls it (pair.lead). It listens on nothing, ever. A slave waits, for ten minutes,
to be found by the master (pair.join) and from then on holds the key the beat's line is
sealed with. The PIN is said only here, on the
master, to whoever runs this as its owner: it is in a file only they can read, and it is
never put on a page, in the app's answers to other programs, or in a log.

The role is kept in this machine's own folder (pair.state_dir), never in git. Two things
read it, and only to ask which of the three it is: the master's app sends its beat to the
slaves it is paired with only while this PC is the master (leading.py), and a keeper
follows a master only while this PC is a slave (keeper.Keeper.paired); on its own, neither
calls or listens (docs/MULTI_MACHINE.md).
"""
import json
import re
from pathlib import Path

from . import pair

ROLES = ('single', 'master', 'slave')


def role_file(folder=None):
    return Path(folder or pair.state_dir()) / 'role.json'


def read(folder=None):
    """How this PC is set up: 'single' (also when nothing was ever chosen), 'master' or 'slave'."""
    try:
        role = json.loads(role_file(folder).read_text(encoding='utf-8'))['role']
    except (OSError, ValueError, KeyError, TypeError):
        return 'single'
    return role if role in ROLES else 'single'


def write(role, folder=None):
    if role not in ROLES:
        raise ValueError('a role is single, master or slave')
    path = role_file(folder)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({'role': role}) + '\n', encoding='utf-8')


def _spaced(pin):
    return f'{pin[:3]} {pin[3:]}'


def _typed(words):
    """A PIN as someone types it: spaces and dashes between the digits are let be."""
    return re.sub(r'[\s-]', '', words)


def be_single(folder=None, say=print):
    write('single', folder)
    say('This PC is used on its own. Nothing listens and nothing is called.')


def be_master(pin=None, folder=None, say=print):
    """Make this PC the master with `pin` as its PIN (one is made when none is given)."""
    pin = pair.new_pin() if pin is None else _typed(pin)
    pair.set_pin(pin, folder)
    write('master', folder)
    say(f'This PC is the master. Its PIN is  {_spaced(pin)}')
    say('A slave is asked for it once, when it is set up. To see it again: python3 -m orchestratorgb.link.role pin')
    say('To let a slave in, open pair mode on this PC: python3 -m orchestratorgb.link.role pair')


def be_slave(pin, folder=None, bind=None, master=None, port=None, window=pair.WINDOW, say=print):
    """Make this PC a slave of the master whose PIN was typed: wait to be paired. It is a
    slave only once that went right; until then it stays what it was."""
    if bind is None:
        found = pair.wired_networks()
        if len(found) != 1:
            raise pair.Wrong('this PC has more than one network: say which address to listen on with --bind')
        bind = found[0][0]
    how = {} if port is None else {'port': port}
    say('Now open pair mode on the master: python3 -m orchestratorgb.link.role pair')
    leader = pair.join(_typed(pin), pair.leader_key_file(folder), bind, leader=master, window=window, say=say, **how)
    write('slave', folder)
    say(f'Paired. This PC is a slave of the master at {leader}.')
    return leader


def pair_mode(folder=None, player=None, port=None, window=pair.WINDOW, say=print):
    """On the master: open pair mode, and pair with the slave that waits with the PIN."""
    if read(folder) != 'master':
        raise pair.Wrong('this PC is not set up as the master (python3 -m orchestratorgb.link.role)')
    pin = pair.own_pin(folder)
    if pin is None:
        raise pair.Wrong('the master has no PIN yet: python3 -m orchestratorgb.link.role pin --new')
    how = {} if port is None else {'port': port}
    lock = pair.Lock(Path(folder) / 'beat-pairing.json') if folder else None
    found = pair.lead(pin, folder, player=player, window=window, lock=lock, say=say, **how)
    say(f'Paired with the slave at {found}. Pair mode is closed.')
    return found


def show(folder=None, say=print):
    role = read(folder)
    if role == 'single':
        say('This PC is used on its own.')
    elif role == 'master':
        slaves = pair.players(folder)
        say('This PC is the master' + (f', with {len(slaves)} slave{"" if len(slaves) == 1 else "s"}: {", ".join(slaves)}.'
                                       if slaves else ', with no slave paired yet.'))
        left = (pair.Lock(Path(folder) / 'beat-pairing.json') if folder else pair.Lock()).left()
        if left:
            say(f'After wrong tries pair mode stays closed for another {pair._minutes(left)} (python3 -m orchestratorgb.link.role unlock).')
    else:
        leader = pair.kept(pair.leader_key_file(folder))
        say(f'This PC is a slave of the master at {leader}.' if leader else 'This PC is a slave, but holds no pairing: set it up again.')
    return role


def _questions(folder, say, ask, extra):
    say('How is this PC used?')
    say('  1  on its own')
    say('  2  with other PCs')
    while (many := ask('1 or 2: ').strip()) not in ('1', '2'):
        pass
    if many == '1':
        return be_single(folder, say)
    say('Is this PC the master or a slave?')
    say('  m  the master: it leads, and the others follow it')
    say('  s  a slave: it follows the master')
    while (which := ask('m or s: ').strip().lower()[:1]) not in ('m', 's'):
        pass
    if which == 'm':
        say('Choose a PIN of six digits. A slave is asked for it once, when it is set up.')
        say('(Press Enter and one is made for you.)')
        while True:
            pin = _typed(ask('PIN: '))
            if not pin:
                return be_master(None, folder, say)
            try:
                if pair.easy(pin):
                    say('That one is among the first anyone would try. Another:')
                    continue
            except ValueError:
                say('Six digits, please.')
                continue
            if _typed(ask('The same PIN again: ')) != pin:
                say('Those two were not the same. Once more:')
                continue
            return be_master(pin, folder, say)
    while True:
        pin = _typed(ask("The master's PIN: "))
        try:
            pair._pin(pin)
            break
        except ValueError:
            say('Six digits, please.')
    return be_slave(pin, folder, say=say, **extra)


def main(argv=None, say=print, ask=input):
    import argparse

    parser = argparse.ArgumentParser(prog='python3 -m orchestratorgb.link.role', description=__doc__.split('\n')[0])
    parser.add_argument('what', nargs='?', choices=('show', 'pin', 'pair', 'unlock'))
    which = parser.add_mutually_exclusive_group()
    which.add_argument('--single', action='store_true', help='this PC is used on its own')
    which.add_argument('--master', action='store_true', help='this PC is the master')
    which.add_argument('--slave', action='store_true', help="this PC is a slave: needs the master's --pin")
    parser.add_argument('--pin', help="six digits: the master's own, or on a slave the one its master has")
    parser.add_argument('--new', action='store_true', help='with pin: change the PIN (asked for, or --pin)')
    parser.add_argument('--master-address', help="on a slave: the master's address, when it is known; no other caller is heard")
    parser.add_argument('--slave-address', help="with pair: the slave's address, when it is known; no other is tried")
    parser.add_argument('--bind', help='on a slave: the one address to listen on')
    parser.add_argument('--port', type=int, help="the slave's port, when it is not the usual one")
    parser.add_argument('--folder', help="this machine's own folder, when it is not the usual one")
    args = parser.parse_args(argv)
    folder = args.folder
    try:
        if args.what == 'show':
            show(folder, say)
        elif args.what == 'unlock':
            (pair.Lock(Path(folder) / 'beat-pairing.json') if folder else pair.Lock()).right()
            say('Cleared: pair mode can be opened again.')
        elif args.what == 'pair':
            pair_mode(folder, args.slave_address, args.port, say=say)
        elif args.what == 'pin':
            if read(folder) != 'master':
                raise pair.Wrong('only the master has a PIN of its own (python3 -m orchestratorgb.link.role)')
            if args.new:
                be_master(args.pin, folder, say) if args.pin else _new_pin(folder, say, ask)
            else:
                pin = pair.own_pin(folder)
                say(f"This master's PIN is  {_spaced(pin)}" if pin else 'The master has no PIN yet: python3 -m orchestratorgb.link.role pin --new')
        elif args.single:
            be_single(folder, say)
        elif args.master:
            be_master(args.pin, folder, say)
        elif args.slave:
            if not args.pin:
                raise pair.Wrong("a slave needs the master's PIN: --pin")
            be_slave(args.pin, folder, args.bind, args.master_address, args.port, say=say)
        else:
            _questions(folder, say, ask, {'bind': args.bind, 'master': args.master_address, 'port': args.port})
        return 0
    except (pair.Wrong, ValueError, OSError) as error:
        say(str(error))
        return 2
    except KeyboardInterrupt:
        say('stopped')
        return 130


def _new_pin(folder, say, ask):
    while True:
        pin = _typed(ask('The new PIN (Enter makes one): '))
        if not pin:
            return be_master(None, folder, say)
        try:
            return be_master(pin, folder, say)
        except ValueError as error:
            say(str(error))


if __name__ == '__main__':
    raise SystemExit(main())
