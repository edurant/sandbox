-- Simplify document formatting for terminal Markdown rendering.

-- Normalize nonbreaking spaces for terminal viewing.
function Str(el)
    el.text = el.text:gsub("\u{00A0}", " ")
    return el
end

-- Remove redundant trailing whitespace and line breaks.
function Inlines(inlines)
    while #inlines > 0 do
        local tag = inlines[#inlines].tag

        if tag == "LineBreak" or
           tag == "SoftBreak" or
           tag == "Space" then
            inlines:remove(#inlines)
        else
            break
        end
    end

    return inlines
end

-- Convert headings within list items to bold paragraphs.
local function simplify_item(item)
    return item:walk {
        Header = function(h)
            return pandoc.Para({pandoc.Strong(h.content)})
        end
    }
end

function BulletList(list)
    for i, item in ipairs(list.content) do
        list.content[i] = simplify_item(item)
    end
    return list
end

OrderedList = BulletList
