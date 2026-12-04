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