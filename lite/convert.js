#!/usr/bin/env node
// Converts a Windows cursor pack (a folder or a .zip) into a theme archive, with the same code the
// CursorPort page uses. Prints a JSON report.
//
//   node convert.js SOURCE OUTPUT.tar.gz [largest size]
'use strict';
const fs = require('fs');
const path = require('path');
const CP = require(fs.existsSync(path.join(__dirname, 'cursorport-core.js'))
    ? './cursorport-core.js'
    : '../js/cursorport-core.js');

const isCursor = (p) => /\.(ani|cur)$/i.test(p);
const dirOf = (p) => p.slice(0, p.lastIndexOf('/') + 1);

// Every cursor and .inf file below a folder, a few levels deep.
function walk(root, below = '', depth = 0, found = []) {
    for (const entry of fs.readdirSync(path.join(root, below), { withFileTypes: true })) {
        const relative = below ? `${below}/${entry.name}` : entry.name;
        if (entry.isDirectory() && depth < 4) walk(root, relative, depth + 1, found);
        else if (entry.isFile() && /\.(ani|cur|inf|zip)$/i.test(entry.name)) {
            if (found.length > 600) throw new Error('Too many files here. Choose the pack’s own folder.');
            found.push({ path: relative, full: path.join(root, relative) });
        }
    }
    return found;
}

async function load(source) {
    if (fs.statSync(source).isDirectory()) {
        const files = walk(source).filter((f) => !/\.zip$/i.test(f.path));
        return files.map((f) => ({ path: f.path, bytes: fs.readFileSync(f.full) }));
    }
    if (!/\.zip$/i.test(source)) throw new Error('Choose a folder or a .zip file.');
    return CP.readZip(fs.readFileSync(source));
}

async function main([source, output, largest = '64']) {
    if (!source || !output) throw new Error('usage: convert.js SOURCE OUTPUT.tar.gz [largest size]');
    const files = await load(source);
    const cursorFiles = files.filter((f) => isCursor(f.path));
    if (!cursorFiles.length) throw new Error('No .ani or .cur files were found in it.');

    // The folder holding the most cursors is the pack; others hold previews or other sizes.
    const counts = new Map();
    for (const f of cursorFiles) counts.set(dirOf(f.path), (counts.get(dirOf(f.path)) || 0) + 1);
    const mainDir = [...counts].sort((a, b) => b[1] - a[1] || a[0].length - b[0].length)[0][0];

    const cursors = new Map();
    const errors = [];
    const inMain = cursorFiles
        .filter((f) => dirOf(f.path) === mainDir)
        .sort((a, b) => /\.ani$/i.test(b.path) - /\.ani$/i.test(a.path));
    for (const f of inMain) {
        const name = CP.stripExt(CP.baseName(f.path));
        if (cursors.has(name)) continue;
        try {
            const cursor = await CP.parseCursor(f.bytes, f.path);
            // Larger pictures than the screen can use would only take memory.
            const small = cursor.sizes.filter((s) => s <= Number(largest));
            cursor.sizes = small.length ? small : cursor.sizes.slice(0, 1);
            cursors.set(name, cursor);
        } catch (e) {
            errors.push(`${CP.baseName(f.path)}: ${e.message}`);
        }
    }
    if (!cursors.size) throw new Error('None of the cursor files could be read.');
    const names = [...cursors.keys()];
    const lower = new Map(names.map((n) => [n.toLowerCase(), n]));

    const inf = files
        .filter((f) => /\.inf$/i.test(f.path))
        .map((f) => {
            const parsed = CP.parseInf(f.bytes);
            const hits = Object.values(parsed.mapping).filter((v) => lower.has(v.toLowerCase())).length;
            return { ...parsed, hits, near: dirOf(f.path) === mainDir };
        })
        .sort((a, b) => b.near - a.near || b.hits - a.hits)
        .find((i) => i.hits > 0);
    const mappings = CP.guessMapping(names);
    for (const [role, file] of Object.entries(inf ? inf.mapping : {}))
        if (lower.has(file.toLowerCase())) mappings[role] = lower.get(file.toLowerCase());

    const fallbackName = path.basename(source).replace(/\.zip$/i, '');
    const theme = CP.sanitizeThemeName((inf && inf.schemeName) || fallbackName);
    const built = await CP.buildTheme({ themeName: theme, cursors, mappings, prefix: '', suffix: '', cursorSize: 32 });
    fs.writeFileSync(output, built.bytes);
    console.log(JSON.stringify({
        theme: built.theme,
        gzipped: built.gzipped,
        roles: built.report.map((r) => ({ label: r.label, file: r.file })),
        sizes: [...new Set([...cursors.values()].flatMap((c) => c.sizes))].sort((a, b) => a - b),
        errors,
    }));
}

main(process.argv.slice(2)).catch((e) => {
    console.error(e.message);
    process.exit(1);
});
